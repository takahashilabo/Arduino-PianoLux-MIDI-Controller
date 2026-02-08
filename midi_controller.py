#!/usr/bin/env python3
"""
MIDI to Arduino PianoLux LED Controller
Receives MIDI note events and sends commands to Arduino via serial communication.
"""

import serial
import time
import mido
from dataclasses import dataclass
from typing import Optional, List
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def midi_note_to_name(note: int) -> str:
    """Convert MIDI note number to note name (e.g., 40 -> 'E1')"""
    note_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    octave = (note // 12) - 1
    note_name = note_names[note % 12]
    return f"{note_name}{octave}"


def midi_note_to_led_index(midi_note: int, lowest_midi_note: int, leds_per_octave: int = 23) -> int:
    """
    Convert MIDI note number to LED index based on piano keyboard layout.
    
    Assumes 23 LEDs per octave with white keys at positions: 0, 4, 8, 10, 14, 18, 21
    and black keys at: 2, 6, 12, 16, 20
    
    Args:
        midi_note: MIDI note number
        lowest_midi_note: MIDI note number of the lowest key
        leds_per_octave: LEDs per octave (default 23)
    
    Returns:
        LED index (0-based, 1-indexed in Arduino)
    """
    # Map each semitone (0-11) to its LED position within an octave
    # C=0, C#=2, D=4, D#=6, E=8, F=10, F#=12, G=14, G#=16, A=18, A#=20, B=21
    led_positions = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 21]
    
    # Calculate number of LEDs from lowest note to target note
    semitones_from_lowest = midi_note - lowest_midi_note
    
    # How many complete octaves
    octaves = semitones_from_lowest // 12
    # Semitone within the octave (0-11)
    semitone_in_octave = semitones_from_lowest % 12
    
    # LED index from lowest LED (0-based)
    led_index = (octaves * leds_per_octave) + led_positions[semitone_in_octave]
    
    # Arduino expects 1-indexed, so add 1
    return led_index + 1


# Arduino Command Bytes
CMD_BYTE1 = 0
CMD_BYTE2 = 1
CMD_BLACKOUT = 2
CMD_SET_BRIGHTNESS = 3
CMD_SET_GLOBAL_COLOR = 4
CMD_FADE_RATE = 5
CMD_STRIP_DIRECTION = 6
CMD_NOTE_ON_DEFAULT = 7
CMD_NOTE_OFF = 8
CMD_SPLASH = 9
CMD_SPLASH_MAX_LENGTH = 10
CMD_VELOCITY = 11
CMD_ANIMATION = 12
CMD_SET_BG = 13
CMD_SET_GUIDE = 14
CMD_SET_LED_VISUALIZER = 15
CMD_NOTE_ON = 16


@dataclass
class Config:
    """Configuration for MIDI controller"""
    serial_port: str = "/dev/ttyUSB0"  # Arduino port (macOS: /dev/cu.usbserial-*, Linux: /dev/ttyUSB*, Windows: COM*)
    baud_rate: int = 115200
    midi_input: Optional[str] = None  # If None, lists available inputs
    use_velocity: bool = True  # Use velocity for brightness
    default_color: tuple = (255, 0, 0)  # Red by default (RGB)
    fade_rate: int = 255  # LED fade rate
    num_keys: int = 88  # Number of piano keys (88 for full piano, 76 for 76-key, etc.)
    lowest_midi_note: int = 21  # MIDI note number of the lowest key (21=A0 for 88-key, 33=C1 for 76-key)


class ArduinoPianoLuxController:
    """Controls Arduino PianoLux via serial communication"""

    def __init__(self, config: Config):
        self.config = config
        self.serial = None
        self.active_notes = set()
        self._connect_serial()

    def _connect_serial(self):
        """Establish serial connection to Arduino"""
        try:
            self.serial = serial.Serial(
                self.config.serial_port,
                self.config.baud_rate,
                timeout=1
            )
            time.sleep(2)  # Wait for Arduino to initialize
            logger.info(f"Connected to Arduino on {self.config.serial_port} at {self.config.baud_rate} baud")
        except serial.SerialException as e:
            logger.error(f"Failed to connect to Arduino: {e}")
            raise

    def _send_command(self, *bytes_to_send):
        """Send command bytes to Arduino"""
        if not self.serial or not self.serial.is_open:
            logger.error("Serial connection is not open")
            return

        # Add header bytes
        command = bytearray([CMD_BYTE1, CMD_BYTE2] + list(bytes_to_send))
        try:
            self.serial.write(command)
            logger.debug(f"Sent: {list(command)}")
        except serial.SerialException as e:
            logger.error(f"Failed to send command: {e}")

    def note_on(self, note: int, velocity: int = 100):
        """
        Send note-on command to Arduino
        
        Args:
            note: MIDI note number
            velocity: MIDI velocity (0-127)
        """
        # Map MIDI note to LED index based on piano keyboard layout
        highest_midi_note = self.config.lowest_midi_note + self.config.num_keys - 1

        if note < self.config.lowest_midi_note or note > highest_midi_note:
            logger.warning(f"Note {note} out of range ({self.config.lowest_midi_note}-{highest_midi_note})")
            return
        
        arduino_note = midi_note_to_led_index(note, self.config.lowest_midi_note)

        self.active_notes.add(arduino_note)

        if self.config.use_velocity and velocity > 0:
            # Use COMMAND_VELOCITY to control brightness with velocity
            velocity_byte = int((velocity / 127.0) * 255)
            self._send_command(CMD_VELOCITY, velocity_byte, arduino_note)
        else:
            # Use COMMAND_NOTE_ON_DEFAULT with configured color
            r, g, b = self.config.default_color
            self._send_command(CMD_NOTE_ON, r, g, b, arduino_note)

        note_name = midi_note_to_name(note)
        logger.info(f"Note ON: MIDI {note} ({note_name}) (Arduino {arduino_note}), Velocity: {velocity}")

    def note_off(self, note: int):
        """
        Send note-off command to Arduino
        
        Args:
            note: MIDI note number
        """
        highest_midi_note = self.config.lowest_midi_note + self.config.num_keys - 1

        if note < self.config.lowest_midi_note or note > highest_midi_note:
            return
        
        arduino_note = midi_note_to_led_index(note, self.config.lowest_midi_note)

        self.active_notes.discard(arduino_note)
        self._send_command(CMD_NOTE_OFF, arduino_note)
        note_name = midi_note_to_name(note)
        logger.info(f"Note OFF: MIDI {note} ({note_name}) (Arduino {arduino_note})")

    def set_color(self, r: int, g: int, b: int):
        """Set global LED color"""
        r = max(0, min(255, r))
        g = max(0, min(255, g))
        b = max(0, min(255, b))
        self._send_command(CMD_SET_GLOBAL_COLOR, r, g, b)
        self.config.default_color = (r, g, b)
        logger.info(f"Set color to RGB({r}, {g}, {b})")

    def set_brightness(self, brightness: int):
        """Set global brightness (0-255)"""
        brightness = max(0, min(255, brightness))
        self._send_command(CMD_SET_BRIGHTNESS, brightness)
        logger.info(f"Set brightness to {brightness}")

    def set_fade_rate(self, fade_rate: int):
        """Set LED fade rate (0-255, higher = faster fade)"""
        fade_rate = max(0, min(255, fade_rate))
        self._send_command(CMD_FADE_RATE, fade_rate)
        self.config.fade_rate = fade_rate
        logger.info(f"Set fade rate to {fade_rate}")

    def blackout(self):
        """Turn off all LEDs"""
        self._send_command(CMD_BLACKOUT)
        self.active_notes.clear()
        logger.info("Blackout - all LEDs off")

    def list_midi_inputs(self) -> List[str]:
        """List available MIDI input ports"""
        return mido.get_input_names()

    def close(self):
        """Close serial connection"""
        if self.serial and self.serial.is_open:
            self.serial.close()
            logger.info("Serial connection closed")


class MIDIListener:
    """Listens to MIDI input and forwards to Arduino controller"""

    def __init__(self, controller: ArduinoPianoLuxController, midi_input_name: Optional[str] = None):
        self.controller = controller
        self.midi_input = None
        self._connect_midi(midi_input_name)

    def _connect_midi(self, midi_input_name: Optional[str]):
        """Connect to MIDI input"""
        available_inputs = mido.get_input_names()
        
        if not available_inputs:
            raise RuntimeError("No MIDI input devices found")

        logger.info(f"Available MIDI inputs: {available_inputs}")

        if midi_input_name is None:
            # Use first available input
            midi_input_name = available_inputs[0]
            logger.info(f"No MIDI input specified, using first available: {midi_input_name}")
        elif midi_input_name not in available_inputs:
            raise ValueError(f"MIDI input '{midi_input_name}' not found. Available: {available_inputs}")

        try:
            self.midi_input = mido.open_input(midi_input_name)
            logger.info(f"Connected to MIDI input: {midi_input_name}")
        except Exception as e:
            logger.error(f"Failed to open MIDI input: {e}")
            raise

    def run(self):
        """Listen for MIDI messages and control LEDs"""
        logger.info("Starting MIDI listener...")
        try:
            for message in self.midi_input:
                if message.type == 'note_on':
                    if message.velocity > 0:
                        self.controller.note_on(message.note, message.velocity)
                    else:
                        # Some systems send note_on with velocity 0 instead of note_off
                        self.controller.note_off(message.note)
                elif message.type == 'note_off':
                    self.controller.note_off(message.note)
                elif message.type == 'control_change':
                    # CC 7 is typically volume
                    if message.control == 7:
                        brightness = int((message.value / 127.0) * 255)
                        self.controller.set_brightness(brightness)
        except KeyboardInterrupt:
            logger.info("MIDI listener interrupted by user")
        finally:
            if self.midi_input:
                self.midi_input.close()

    def close(self):
        """Close MIDI connection"""
        if self.midi_input:
            self.midi_input.close()
            logger.info("MIDI input closed")


def main():
    """Main entry point"""
    import sys
    import argparse

    parser = argparse.ArgumentParser(description="MIDI to Arduino PianoLux LED Controller")
    parser.add_argument("--port", default="/dev/cu.usbmodem3101", help="Serial port (default: /dev/ttyUSB0)")
    parser.add_argument("--baud", type=int, default=115200, help="Baud rate (default: 115200)")
    parser.add_argument("--midi", help="MIDI input device name")
    parser.add_argument("--list-midi", action="store_true", help="List available MIDI inputs and exit")
    parser.add_argument("--color", nargs=3, type=int, default=[255, 0, 0], metavar=('R', 'G', 'B'),
                        help="Default LED color in RGB (default: 255 0 0)")
    parser.add_argument("--no-velocity", action="store_true", help="Disable velocity-based brightness")
    parser.add_argument("--num-keys", type=int, default=76, help="Number of piano keys (default: 88, use 76 for 76-key piano)")
    parser.add_argument("--lowest-note", type=int, default=28, help="MIDI note number of lowest key (default: 21=A0 for 88-key, use 33=C1 for 76-key)")

    args = parser.parse_args()

    # Create configuration
    config = Config(
        serial_port=args.port,
        baud_rate=args.baud,
        midi_input=args.midi,
        use_velocity=not args.no_velocity,
        default_color=tuple(args.color),
        num_keys=args.num_keys,
        lowest_midi_note=args.lowest_note
    )

    # Create Arduino controller
    controller = ArduinoPianoLuxController(config)

    # List MIDI inputs if requested
    if args.list_midi:
        print("Available MIDI inputs:")
        for i, name in enumerate(controller.list_midi_inputs()):
            print(f"  {i}: {name}")
        controller.close()
        sys.exit(0)

    # Create and run MIDI listener
    try:
        listener = MIDIListener(controller, args.midi)
        listener.run()
    except Exception as e:
        logger.error(f"Error: {e}")
        sys.exit(1)
    finally:
        listener.close()
        controller.close()


if __name__ == "__main__":
    main()
