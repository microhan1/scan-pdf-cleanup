# 책갈피 툴 – 스캔 PDF 보정

[English](README.en.md) · [中文](README.zh-CN.md) · [日本語](README.ja.md)

누렇고 흐린 스캔 PDF를 배경은 희게, 글씨는 진하게 바꿔 이북리더기 흑백 화면에서 읽히게 만듭니다. 서버 없음(새 버전 확인만 예외, 끌 수 있음), 설치 없음, 원본 무수정.

![전후 비교](assets/before_after.png)

## 다운로드

- **실행 파일**: [Releases](https://github.com/microhan1/scan-pdf-cleanup/releases)에서 `scan-pdf-cleanup.exe`를 받아 더블클릭. 설치 없이 바로 실행됩니다. 받은 파일을 처음 켤 때는 창이 뜨기까지 20초 넘게 걸릴 수 있으니 1분쯤 기다려 주세요. 두 번째부터는 빨라집니다.
- **소스 실행**:

```bash
pip install -r requirements.txt
python main.py
```

- **exe 직접 빌드**: `build.bat`을 실행하거나 아래 명령을 씁니다. `--splash assets/splash.png`는 exe를 켤 때 창이 뜨기 전까지 잠깐 보이는 시작 그림입니다.

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name scan-pdf-cleanup --splash assets/splash.png --add-data "lang;lang" --collect-data tkinterdnd2 main.py
```

## 사용법

![프로그램 창](assets/screenshot.png)

1. PDF 파일이나 폴더를 창에 끌어다 놓습니다.
2. 미리보기를 보며 옵션을 조정합니다 (배경 희게 · 글씨 진하게 · 색 모드 · 기울기 보정 · 해상도 150·200·300·600 dpi). 가는 획의 손글씨나 필사본은 600 dpi가 획을 더 잘 살리지만, 300 dpi보다 시간과 메모리가 몇 배 듭니다.
3. **실행**을 누르면 원본 옆에 `<원본명>_clean.pdf`가 만들어집니다.

명령줄로도 쓸 수 있습니다.

```bash
python main.py input.pdf --contrast mid --mode gray --dpi 200 --deskew
```

`python main.py --help`가 OS 언어(한국어 · English · 中文 · 日本語)로 옵션을 보여줍니다.

## 하지 않는 것

- OCR은 하지 않습니다. 결과는 이미지 PDF입니다.
- 여백 자르기, 두쪽 나누기는 별도 툴입니다. 이 툴은 화질만 다룹니다.
- 컬러 사진 위주 잡지 스캔은 대상이 아닙니다.
- 새 버전을 자동으로 내려받거나 바꾸지 않습니다.

## 새 버전 확인

실행할 때 새 버전이 있는지 확인하려고 도구 이름과 버전만 책갈피 서버(chaekgalpi.co.kr)에 보냅니다. 파일은 보내지 않고, 하루 한 번만 확인하며, 설정에서 끌 수 있습니다.

새 버전이 있으면 창 아래에 한 줄로 알려 드립니다. [업데이트]를 누르면 책갈피 툴 페이지가 열립니다. 프로그램이 스스로 내려받거나 교체하지는 않습니다.

## 문의

안 되는 것·불편한 것·바라는 기능은 프로그램 창 위쪽의 「의견·제안 보내기」 또는 https://chaekgalpi.co.kr/tools/scanpdfcleanup#feedback 에서 로그인 없이 보낼 수 있습니다. [GitHub Issues](https://github.com/microhan1/scan-pdf-cleanup/issues)도 그대로 받습니다.

## 시리즈

스캔본 한 파일을 세 도구에 차례로 통과시키면 이북리더기에서 또렷하게 읽힙니다. 이 저장소는 가운데 「보정」입니다.

![두쪽 나누기 → 보정 → 여백 자르기](assets/workflow.png)

- 책갈피 툴: [여백 자르기 (TrimPDF)](https://github.com/microhan1/TrimPDF) · [두쪽 나누기 (spread-split)](https://github.com/microhan1/spread-split) · [목차 책갈피 넣기 (pdf-toc-add)](https://github.com/microhan1/pdf-toc-add)
- [책갈피 라이브러리](https://chaekgalpi.co.kr/tools/scanpdfcleanup?utm_source=github&utm_medium=referral&utm_campaign=tool_cta&utm_content=scanpdfcleanup) — 읽은 책과 독서록을 기록하는 웹 서비스. 정리한 책을 다 읽으면 한 줄 남겨 보세요.

## 라이선스

소스 코드는 MIT입니다. [LICENSE](LICENSE) 참조.

Releases의 exe에는 [PyMuPDF](https://github.com/pymupdf/PyMuPDF)(AGPL-3.0)가 함께 들어 있어, exe 전체는 AGPL-3.0 조건을 따릅니다. 해당 소스는 이 저장소와 PyMuPDF 저장소에서 받을 수 있습니다. exe에 포함된 구성 요소와 라이선스 전문은 [THIRD_PARTY_LICENSES.txt](THIRD_PARTY_LICENSES.txt)에 있습니다.
