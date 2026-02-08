# Arduino PianoLux MIDI Controller

MIDI ノート信号を受信して、Arduino PianoLux に対してシリアル通信でコマンドを送信するPythonプログラムです。

FastLED ライブラリを使用したテープLED制御に対応しています。

## セットアップ

### 依存関係のインストール

`uv` を使ってプロジェクトをセットアップします：

```bash
cd Arduino_PianoLux_Python
uv sync
```

### ポート設定

Arduino が接続されているシリアルポートを確認します：

- **macOS**: `/dev/cu.usbserial-*` または `/dev/cu.usbmodem*`
- **Linux**: `/dev/ttyUSB0` など
- **Windows**: `COM3` など

## 実行方法

### MIDI入力デバイスを一覧表示

```bash
uv run midi_controller.py --list-midi
```

### プログラムを実行

```bash
uv run midi_controller.py --port /dev/cu.usbserial-1410 --midi "Your MIDI Device Name"
```

### オプション

```
--port PORT              シリアルポート (デフォルト: /dev/ttyUSB0)
--baud BAUD             ボーレート (デフォルト: 115200)
--midi MIDI_DEVICE      MIDI入力デバイス名
--list-midi             利用可能なMIDI入力を表示して終了
--color R G B           デフォルトLED色 (RGB値: 0-255)
--no-velocity           速度ベースの明度制御を無効化
```

### 使用例

```bash
# macOS での典型的な実行
uv run midi_controller.py --port /dev/cu.usbserial-1410 --color 255 100 0

# MIDI入力がある場合は指定
uv run midi_controller.py --port /dev/cu.usbserial-1410 --midi "Virtual Keyboard"
```

## プロトコル

Arduino との通信プロトコル：

各コマンドは以下の形式で送信されます：
```
[0x00] [0x01] [COMMAND] [DATA...]
```

### コマンド一覧

- `COMMAND_BYTE1` = 0
- `COMMAND_BYTE2` = 1
- `COMMAND_NOTE_ON` = 16: RGB色と一緒にノート発音
- `COMMAND_NOTE_OFF` = 8: ノートオフ
- `COMMAND_VELOCITY` = 11: 速度に基づいた明度制御
- `COMMAND_SET_BRIGHTNESS` = 3: 全体の明度設定
- `COMMAND_SET_GLOBAL_COLOR` = 4: グローバル色設定
- `COMMAND_FADE_RATE` = 5: フェードレート設定

## 対応ピアノ

88鍵盤ピアノ（MIDI Note 21-108）に対応しています。

## トラブルシューティング

### ポートが見つからない

```bash
# macOS
ls /dev/cu.usb*

# Linux
ls /dev/ttyUSB*
```

### MIDI入力が見つからない

```bash
uv run midi_controller.py --list-midi
```

で利用可能なデバイスを確認してください。

### シリアル接続エラー

- ボーレートが Arduino の設定（115200）と一致していることを確認してください
- USB ケーブルが正しく接続されていることを確認してください
