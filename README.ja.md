# しおりツール – スキャンPDF補正

[한국어](README.md) · [English](README.en.md) · [中文](README.zh-CN.md)

黄ばんで薄いスキャンPDFの背景を白く、文字を濃くして、電子書籍リーダーの白黒画面でも読みやすくします。サーバー不要（新しいバージョンの確認のみ例外、オフにできます）、インストール不要、元ファイルは一切変更しません。

![補正前後](assets/before_after.png)

## ダウンロード

- **実行ファイル**: [Releases](https://github.com/microhan1/scan-pdf-cleanup/releases) から `scan-pdf-cleanup.exe` を取得してダブルクリック。インストールは不要です。ダウンロードしたファイルを初めて起動するときは、ウィンドウが出るまで20秒以上かかることがあります。1分ほどお待ちください。2回目からは速くなります。
- **ソースから実行**:

```bash
pip install -r requirements.txt
python main.py
```

- **exe を自分でビルドする**: `build.bat` を実行するか、下のコマンドを使います。`--splash assets/splash.png` は exe を起動してからウィンドウが出るまでの間に表示される小さな起動画像です。

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name scan-pdf-cleanup --splash assets/splash.png --add-data "lang;lang" --collect-data tkinterdnd2 main.py
```

## 使い方

1. PDFファイルまたはフォルダをウィンドウにドロップします。
2. プレビューを見ながらオプションを調整します（背景を白く · 文字を濃く · カラーモード · 傾き補正 · 解像度 150/200/300/600 dpi）。細い手書きの線は 600 dpi の方がよく残りますが、300 dpi より時間とメモリが数倍かかります。
3. **実行**を押すと、元ファイルの隣に `<元の名前>_clean.pdf` が作られます。

コマンドラインでも使えます。

```bash
python main.py input.pdf --contrast mid --mode gray --dpi 200 --deskew
```

`python main.py --help` はOSの言語（한국어 · English · 中文 · 日本語）でオプションを表示します。

## しないこと

- OCRはしません。出力は画像PDFです。
- 余白カットと見開き分割は別ツールです。このツールは画質だけを扱います。
- カラー写真中心の雑誌スキャンは対象外です。
- 新しいバージョンを自動でダウンロードしたり置き換えたりしません。

## 新しいバージョンの確認

起動時に、新しいバージョンがあるかを確認するため、ツール名とバージョンだけをしおりサーバー（chaekgalpi.co.kr）に送ります。ファイルは送らず、確認は一日に一度だけで、設定でオフにできます。

新しいバージョンがあるときは、ウィンドウの下に一行で知らせます。**更新**を押すとしおりツールのページが開きます。プログラムが自分でダウンロードしたり置き換えたりすることはありません。

## お問い合わせ

不具合やご要望は、プログラム画面上部の「ご意見・ご提案を送る」または https://chaekgalpi.co.kr/en/tools/scanpdfcleanup#feedback から、ログインなしで送れます。[GitHub Issues](https://github.com/microhan1/scan-pdf-cleanup/issues) も引き続き受け付けています。

## シリーズ

- しおりツール: [余白カット (TrimPDF)](https://github.com/microhan1/TrimPDF) · [見開き分割 (spread-split)](https://github.com/microhan1/spread-split) · [目次しおり (pdf-toc-add)](https://github.com/microhan1/pdf-toc-add)
- [しおりライブラリ（Chaekgalpi Library）](https://chaekgalpi.co.kr/tools/scanpdfcleanup?utm_source=github&utm_medium=referral&utm_campaign=tool_cta&utm_content=scanpdfcleanup) — 読んだ本と読書記録を残すウェブサービス（韓国語のみ）

## ライセンス

ソースコードは MIT です。[LICENSE](LICENSE) を参照。

Releases の exe には [PyMuPDF](https://github.com/pymupdf/PyMuPDF)（AGPL-3.0）が同梱されているため、exe 全体は AGPL-3.0 の条件で配布されます。対応するソースはこのリポジトリと PyMuPDF のリポジトリです。 exe に同梱されたコンポーネントとライセンス全文は [THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt) にあります。
