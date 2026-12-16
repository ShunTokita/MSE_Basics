# MSE_Basics

材料工学基礎（学部1年生）の学習支援ツール。英語の教科書（Callister & Rethwisch, Materials Science and Engineering: An Introduction, 10th ed.）を読み進めるための、章・節ごとの日本語の解説と用語集。

公開ページ：`docs/` を GitHub Pages で配信する。開発計画は [PLAN.md](PLAN.md)。

## 構成
- `src/site.yaml` サイトの題名、章の一覧（id・番号・日本語名・英語名）
- `src/chapters/<章>/toc.yaml` その章の節の一覧（教科書の §、独自の見出し、節id）。このファイルが無い章は「準備中」
- `src/chapters/<章>/sections/<節id>.md` 節ごとの本文
- `src/terms.yaml` 全章共通の用語集（`sec: {ch08: ["8-5b"]}` で該当する節を示す）
- `icons/` タブ用とホーム画面用のアイコン（`mk.py` で作る）
- `template.html` 画面、`build.py` ビルド。大学院講義（MC_Advanced_Interface_Eng）の Web 資料から移植

## ビルド
    npm install          # KaTeX（数式をビルド時に MathML へ変換）
    pip install pyyaml pillow
    python3 build.py     # docs/ を作り直し、不足している用語・節・式の誤りを報告する

## 本文の書き方
- 数式：`$...$`（行内）、`::math` の次の行から1行1式（LaTeX）
- 教科書への案内：`::tb 図 8.9 | 何を見ればよいか`。種類は 図・表・例題・確認・式・節。続けて書いた行は1つの「教科書を開こう」欄になる
- 同じ章の節へのリンク：`[[#8-5a|表示文字]]`、他の章の節：`[[#ch07/7-8|表示文字]]`、用語へのリンク：`[[termid|表示文字]]`
- 用語は別名を含めて本文中で自動的にリンクされる（見出しを除く）
- 書き方の決まり（著作権・文体）は PLAN.md の「説明文の書き方の決まり」を参照
