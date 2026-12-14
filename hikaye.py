name: Hikaye Uret

on:
  workflow_dispatch:

jobs:
  uret:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - name: ffmpeg kur
        run: sudo apt-get update && sudo apt-get install -y ffmpeg
      - run: pip install -r requirements.txt
      - run: python hikaye.py
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
      - run: python ses.py
      - uses: actions/upload-artifact@v4
        with:
          name: cikti
          path: |
            bolum.txt
            ses.mp3
