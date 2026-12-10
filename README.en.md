# Chaekgalpi Tools – Scan PDF Cleanup

[한국어](README.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

Turns yellowed, faint scanned PDFs into white pages with dark text so they read well on a black-and-white e-reader. No server (except the update check, which can be switched off), no install, the original file is never modified.

![Before and after](assets/before_after.png)

## Download

- **Executable**: grab `scan-pdf-cleanup.exe` from [Releases](https://github.com/microhan1/scan-pdf-cleanup/releases) and double-click it. Nothing to install. The first start of a downloaded file can take more than 20 seconds before the window appears, so please give it about a minute. Later starts are faster.
- **Run from source**:

```bash
pip install -r requirements.txt
python main.py
```

- **Build the exe yourself**: run `build.bat` or the command below. `--splash assets/splash.png` is the small start picture shown while the exe unpacks, before the window appears.

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name scan-pdf-cleanup --splash assets/splash.png --add-data "lang;lang" --collect-data tkinterdnd2 main.py
```

## Usage

1. Drop PDF files or a folder onto the window.
2. Adjust the options while watching the preview (whiten background · darken text · color mode · deskew · resolution 150/200/300/600 dpi). 600 dpi keeps thin handwritten strokes better, but takes several times the time and memory of 300 dpi.
3. Press **Run**. `<name>_clean.pdf` is written next to the original.

There is a command line too.

```bash
python main.py input.pdf --contrast mid --mode gray --dpi 200 --deskew
```

`python main.py --help` prints the options in your OS language (한국어 · English · 中文 · 日本語).

## What it does not do

- No OCR. The output is an image PDF.
- Margin cropping and two-page splitting are separate tools. This one only handles image quality.
- Color-photo magazines are out of scope.
- It never downloads or replaces a new version by itself.

## Checking for updates

On start the tool sends only its name and version to the Chaekgalpi server (chaekgalpi.co.kr) to ask whether a newer version exists. No file is sent, it asks once a day, and you can switch it off in the settings.

When there is one, a single line appears at the bottom of the window. **Update** opens the Chaekgalpi Tools page; the program never downloads or replaces anything by itself.

## Feedback

Tell us what's broken or missing with **Feedback & suggestions** at the top of the program window, or at https://chaekgalpi.co.kr/en/tools/scanpdfcleanup#feedback — no sign-in needed. [GitHub Issues](https://github.com/microhan1/scan-pdf-cleanup/issues) are still welcome.

## Series

- Chaekgalpi Tools: [Margin Crop (TrimPDF)](https://github.com/microhan1/TrimPDF) · [Two-page Split (spread-split)](https://github.com/microhan1/spread-split) · [TOC Bookmarks (pdf-toc-add)](https://github.com/microhan1/pdf-toc-add)
- [Chaekgalpi Library](https://chaekgalpi.co.kr/en/tools/scanpdfcleanup?utm_source=github&utm_medium=referral&utm_campaign=tool_cta&utm_content=scanpdfcleanup) — a web service for logging the books you read and writing reviews (tools page in English; the reading-log service itself is in Korean)

## License

The source code is MIT. See [LICENSE](LICENSE).

The exe on Releases bundles [PyMuPDF](https://github.com/pymupdf/PyMuPDF) (AGPL-3.0), so the exe as a whole is distributed under AGPL-3.0 terms. The corresponding source is this repository and the PyMuPDF repository. The bundled components and their full license texts are in [THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt).
