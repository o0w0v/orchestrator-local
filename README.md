# Orchestrator Local 0.8.2 — チャットから使う自動分担

**CSVやJSONを1つ添付して、いつものチャットで依頼できます。** 例えば「取消を除き、部署別の件数と金額をCSVにして」と伝えてください。

0.8.2では、小さな表の集計やグループ化は、ONでも会話側がそのまま作成・検算します。分担の準備にかかる費用を避けるためです。必要なファイルはチャットから受け取れます。直接処理した依頼はアプリのジョブ履歴に残りません。

分担をONにすると、アプリが入力と出力の条件を調べ、必要な場合だけLunaが作業を分類します。過去の品質と確認・修復まで含めた費用をもとに、会話側・Luna・PC内のGemmaから担当を決めます。会話側が結果を確認し、利用に支障のある箇所だけ直します。

例えば、訂正履歴のある明細で集計条件がはっきりしている場合は、Lunaの分類を省けます。アプリでデータを保存するときは日本語の文字化けも検査します。振り分け結果には使った知識の版が残ります。[担当の選び方と実験結果](docs/ROUTING_KNOWLEDGE_JA.md)を確認できます。

[図で読む削減効果とMCPのフロー](説明資料/README.md)も公開しています。第1〜第6バッチを合算した[累計3,000課題の結果](説明資料/削減効果.md)では、固定ルールの自動分担の既知小計はSol単独比61.03%、Luna＋Sol比3.60%減、データ完全一致は2,995/3,000件でした。

[実際に比較した課題と期待する結果の6例](説明資料/課題例.md)も掲載しています。

Lunaは既存ChatGPTログイン済みCodex CLIを使い、振り分けにもCloud消費があります。会話モデルがSolならSolが軽い最終確認を行います。別の確認AIを追加したり、任意の会話をSolへ切り替えたりする機能ではありません。接続・ON/OFF・条件共有・測定根拠は[自動分担の説明](docs/ROUTING_JA.md)を参照してください。

[Windows版0.8.2をダウンロード](https://github.com/o0w0v/orchestrator-local/releases/download/v0.8.2/OrchestratorLocal-0.8.2-Setup.exe)して導入できます。[リリースとチェックサム](https://github.com/o0w0v/orchestrator-local/releases/tag/v0.8.2)も公開しています。

> いつものAIへの頼み方はそのまま。作業の一部をPC内のAIに分担させ、クラウドAIの消費を抑えることを目指します。

[English](README_EN.md)

## 使うと何がよいか

ユーザーにとっての本来の狙いは、**今までと同じように依頼して、必要な品質の結果を受け取り、そのためのコストを下げること**です。

表の整理や集計などの実作業をPC内のAIにも分担させ、いつもの会話で結果を受け取ります。受け渡し・差分修正・保存は、この使い方を支える裏側の仕組みです。

### 関連する検証結果

過去のLuna振り分けと軽い確認を使った500件の合成データ作業では、振り分け・設計・確認・必要修復込みの報告usage換算が約41.8％減りました。固定正解との一致は通常Solが500/500件、新方式が499/500件。不一致には証跡の起点IDを含めるかという公開仕様の曖昧さがありました。[測定の条件と限界](docs/ROUTING_JA.md#測定根拠)を参照してください。品質完全同等や、実際の利用で同じ削減率を保証する結果ではありません。

以前の100件比較では約32.78％減、採用データは両方式100/100件正解で、平均active時間は63.10秒から247.32秒へ増えました。[以前の検証結果](docs/EVALUATION_JA.md)とは方式や条件が異なり、率を合算しません。今回のアプリ自体の会話側Creditsはまだ完全計測していません。

### 内部では何をしているか

相談・設計と最終確認を会話側のAIが担当し、実作業の一部をGemmaへ渡します。使える結果はそのまま採用し、必要な箇所だけ直して保存します。詳しい説明は、下の[処理と確認](#処理と確認)と[内部の構成図](DESIGN_JA.md)に残しています。

## この版でできること

対象は、条件がはっきりしているCSV/JSONの整理・集計、一覧と短い報告文、小規模アプリのコード案です。元資料と作成結果を会話で確認し、ファイルとして保存できます。

例えば「電卓アプリを作って」と依頼すると、Codexが必要な範囲を決め、Gemmaにコード案を分担させます。Codexが確認して作業フォルダへ反映し、起動・テストまで行います。小さく直接処理した方がよい仕事はCodexが処理します。ONは、すべての開発作業を自動で分担する設定ではありません。

Windowsで、既存Ollamaの`gemma4:26b`を実行できるPCが対象。GUI配布版はPythonを同梱し、ソース版にはPython 3.11以降が必要。RTX 3080 10GBを搭載したWindows PCで実機確認したが、別PC・全GPUでの動作を確認したものではない。モデルの重みとOllamaは配布に含まない。macOS/Linux、ブラウザだけの利用はこの版の動作確認対象外。

## Windowsで始める

[インストーラをダウンロード](https://github.com/o0w0v/orchestrator-local/releases/download/v0.8.2/OrchestratorLocal-0.8.2-Setup.exe)して開き、案内に沿って「次へ」で進めてください。管理者権限やPythonの手動導入は不要です。既存のOllamaとGemma4:26b、Luna振り分けにはChatGPTログイン済みCodex CLIが必要です。

1. 検出した保存先・Ollamaを確認し、「インストールする」を押します。
2. デスクトップの設定でOrchestrator LocalのMCP接続を再起動し、新しい会話を開きます。必要ならアプリを再起動します。
3. スタートメニューからOrchestrator Localを開き、使いたいときにONにします。

以前の導入があれば、設定・モデルの場所・成果物・自動起動を引き継ぎます。登録解除やフォルダ移動は不要です。設定はバックアップし、利用者が変更したSkillや作業中の依頼がある場合は上書きせず案内します。

|切り替え|動作|
|---|---|
|ON|必要なときにLunaが分類し、会話側・Luna・Gemmaから担当を選ぶ|
|OFF|新しいLuna振り分け・Gemma作業を開始せず、通常の会話で処理する|

依頼と結果の受け取りはCodexの会話で行います。中央の電源ボタンで切り替えます。ONは緑のリング、OFFはグレーで表示し、文字でも状態を確認できます。セットアップ直後はOFFです。更新後もONになっているか確認してください。ONでも「今回は使わない」という指示を優先します。設定・履歴は「詳細」にあります。

ON/OFFは再起動なしで反映します。進行中の作業は継続し、待機中は次にONにするまで保留します。同じ保存先を使う会話で共通です。Skill登録は残ります。

詳しい[使い方と更新](docs/GUI_JA.md)、[リリースとSHA-256](https://github.com/o0w0v/orchestrator-local/releases/tag/v0.8.2)も参照してください。手動配置向けのZIPも残しています。Windows版は未署名の初期版です。

## ソースから導入する

このリポジトリをcloneまたはZIPで展開し、`pyproject.toml`のあるルートフォルダをPowerShellで開く。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock
.\.venv\Scripts\python.exe setup_local.py
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe setup_local.py --register
.\.venv\Scripts\pythonw.exe start-gui.pyw
```

既存OllamaがPATHで見つからなければ、最初の`setup_local.py`に`--ollama-exe`で実ファイルを指定する。標準的な配置例は`--ollama-exe "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"`。モデルを別フォルダに置いている場合だけ`--ollama-models "既存のモデルフォルダ"`も指定する。モデルの自動ダウンロードは行わない。

接続登録後、デスクトップアプリの設定からMCPを再起動し、新しい会話を開く。必要ならアプリを再起動する。接続の仕組みは[公式のデスクトップMCP説明](https://learn.chatgpt.com/docs/extend/mcp)を参照。アカウントやクライアントでLocal MCPが使えることが前提となる。

PowerShellがスクリプト実行を制限する環境では、そのPCの方針に従って実行する。MCP接続登録だけでは独立実行サービスは起動しない。

## 最初の依頼

新しい会話に[売上明細のサンプル](examples/group-example.csv)を添付し、次のように依頼します。

> cancelled が true の行を除き、group 別の件数と金額の合計を初出順で集計してください。0円とマイナスも含めてください。JSONの groups と、group・count・sum の3列のCSV、短い共有文をファイルでください。

取消2件を除き、東京3件・2,800円、大阪2件・800円、福岡1件・450円の合計4,050円になります。現在の分類は列名と依頼内容の両方を照合します。異なる列名を自動で読み替える機能はありません。

別の例として、セットアップ時にinboxへコピーされる在庫サンプルも使えます。

```text
inboxのinventory-example.jsonを使って、注文ID順に在庫を引き当て、一覧CSVと短い共有文を作ってください。
取消はEXCLUDEDで引当・不足0。対象は引当=min(注文数,残在庫)//lot*lot、不足=注文数-引当とし、引当数だけ在庫を減らします。
数量と件数を区別し、不足がある場合は資料に基づく実際の原因を書いてください。使える成果物はそのまま採用し、必要な箇所だけ直してください。
```

チャットにCSVやJSONを1つ添付し、「取消を除き、部署ごとの件数と金額をCSVにまとめて」と依頼します。許可フォルダ外でもチャットが本文を読めれば分担できます。パスしか渡らず読めない場合は「詳細」→「履歴」→「入力ファイルを追加」で選び、チャットにファイル名を伝えてください。ファイルを更新した場合は新しい依頼として渡してください。

チャットを起動する側が送信ごとに選択ファイルを登録すると、MCPがその1件を直接読み取れます。会話で本文を転記する必要がなくなります。[実装条件](docs/ROUTING_JA.md#添付を登録できるチャットホスト)を満たすホスト向けの機能です。標準接続ではinboxまたは添付本文を使います。

送信単位で添付を登録できる開発用ホストでは、Gemma作成時に会話のターンを終了し、処理結果が届いた後に同じ会話を再開できます。[ホスト側の手順](docs/ROUTING_JA.md#gemmaを待つ間に会話を休止する場合)を参照してください。公開版の標準接続はこの動作を自動で有効にしません。

分担するときは、許可フォルダ内なら`input_paths`を使います。それ以外は会話で取得したCSV・JSONの全文を`dispatch_data`の`attachment`に渡します。後者のSHA-256は受け取ったUTF-8本文が対象です。元ファイルのバイト列との一致は保証しません。分担時には資料がクラウドにも渡ります。外部送信できない資料には使わないでください。

実測済みの条件に合わない資料や、複数の入力パスを突き合わせる作業は会話側が担当します。上の在庫引当例もこの扱いです。TXT・MDは引き続きinboxから読めます。既存コードの必要箇所はCodexが読み取ります。Office GUI操作やWeb調査はこのアプリの対象外です。

出力はジョブごとに`artifact.json`、`data.json`、`report.md`、指定したCSV。追加修正は新しいresult版へ保存されるので前のファイルも残る。保存先は`local_status`や完了した保存ツールの結果から分かる。

コード案は、確認後の`source/`に指定した相対パスで保存します。このアプリ自体はリポジトリの編集やコード実行を行いません。Codexが内容を確認して、依頼された作業先へコピーし、必要なテストをします。[コード作業の流れと対象範囲](docs/CODE_JA.md)を参照してください。

会話に専用MCPツールが表示されず、シェルを利用できる場合は、Skillに同梱した補助経路をCodexが使用できます。利用者がコマンドを入力する必要はありません。どちらの経路も同じON/OFF・依頼キー・確認と保存処理を使います。

## 保存先・起動・接続設定

既定の入力フォルダは利用者の`Documents/Codex/OrchestratorLocal/inbox`、結果は同じデータフォルダの`jobs`。厳密な場所はセットアップ結果と`local_status`に表示される。PC固有のパスは`local-settings.json`に作り、GitHubには送らない。

`--register`はこのMCPと同名Skillだけを追加し、既存config.tomlはバックアップする。同名の異なる接続/Skillを上書きしない。`local-settings.json`を変更すると保存先や許可入力フォルダを調整できる。接続設定はstdio、コマンドはこのvenvのPython、引数は`serve.py --config local-settings.json`の絶対パス。登録後はアプリのMCP接続を再起動する。

`start-service.ps1`は独立した実行サービスを非表示で起動する。待機中はモデル生成をしない。MCP接続を閉じてもこのサービスが作業を続ける。手動起動設定ではPC再起動後にこのスクリプトを実行する。停止は`.venv\Scripts\python.exe service_entry.py --stop`。アプリを閉じることと、作業を中止することは別であり、中止したいジョブには`cancel_job`を使う。

ログイン時の自動起動を選ぶ場合は`enable-startup.ps1`、解除は`enable-startup.ps1 -Disable`。自分のユーザーのStartupに専用ショートカットを作る。他の自動起動項目は変更しない。

自動起動は既定では登録しない。登録後はコード・venvのフォルダを移動しないこと。絶対パスが変わる場合は、元の場所で登録解除してから新しい場所で登録する。

`plugin.json`と`mcp.json`は同じ部品の配布用manifest。ソース版を使う場合はvenvとローカル設定を作成する。ディレクトリへ公開・審査済みのプラグインとは別である。

## 処理と確認

- アプリは保存したデータのJSON、CSV、共有文を読み直します。元に戻せる共有文の文字化けは自動で直し、修復の記録を残します。文字が失われている場合やデータ値に疑いがある場合は、保存を保留して会話側が元資料と照合します。チャットが直接作ったファイルは会話側で確認します。

- 通常のデータ分担には`dispatch_data`を使います。ONの確認、担当の選択、作成の開始と候補の取得をまとめて行います。`SOL_DIRECT`なら会話で処理します。個別のツールも利用できます。

- データ作業の`GEMMA_DIRECT`は`start_job(routing_id=...)`、`LUNA_REVIEW`は`start_luna_job(routing_id=...)`で元の資料を再利用します。CSV指定は任意の`csv_exports`で渡します。直接依頼の`start_job`も従来通り使えます。同じrequest_keyと入力を再送しても二重生成しません。
- `start_code_job`は元依頼・inputs・作成する相対ファイル名を受け取り、`data.files`のpath/contentでコード案を返す。ファイル名の逸脱や重複を拒否し、採用時だけ結果フォルダへ出力する。
- 生成中は返されたIDで`get_job(wait_seconds=45, compact=true)`。workerは会話のstdio接続から独立して動作し、ジョブはSQLiteへ保存する。アプリやOSがworkerも終了した場合はINTERRUPTEDとし、自動再生成しない。
- 候補は`CANDIDATE_READY`。会話側が元資料で確認して`finalize_job`へACCEPTまたはPATCHを返すまで成果物として採用しない。
- PATCHはJSON Pointer、厳密なbefore/after、利用への影響を指定。重複・親子の重なり・古いhash・形式違反を拒否し、全差分が有効な時だけ保存する。
- ユーザー指定の追加修正は`amend_result`で対象だけ変更。新しい版を作り、Local生成を増やさない。
- `cancel_job`はそのジョブのHTTP接続を閉じる。他のOllama processは止めない。GPU上の実処理停止時刻はOllama側にも依存する。

保存時のCSVはUTF-8 BOM付き。数式として解釈され得る文字列には先頭アポストロフィを付ける。元の値はJSONに保持する。CSVの数値文字列を入力時に推測変換しない。

## 費用・実験との違い

会話側のモデルはアプリで選択したモデル。対象作業の最初の振り分けだけ、既存ChatGPTログイン済みCLIのLuna lowを別に1回使います。別のSol/Terra確認は追加しません。Lunaの報告usageとLocal実測tokens・時間を保存し、会話側の消費Creditsは未計測のnullとして区別します。会話モデル・effortを固定した実験の完全な再現や、実利用の節約額を推測しません。

Gemmaは既存digest・native thinking・ctx65536/output32768・seed/samplingを使用。業務版は既存Ollamaを再利用し、必要な場合だけ所有serverを起動、モデルを5分保持する。100件実験の「毎回fresh load/停止」と条件が異なる。過去の実験成績を業務の品質保証とは扱わない。

既定のdigestは`08ae7ec1744bd7f451c4a530afb39d2673ad9d07a8369b8a33a3613b41212a68`。同じtagでも手元のモデルが別digestなら生成せず停止する。別モデル版を使う場合は利用者が`local-settings.json`を明示変更する必要があり、その構成はこの版の実機確認とは別になる。

入力は許可フォルダ内のファイルに限り、サイズ/形式とLocal入力上限を確認する。候補にshell/tool権限を与えない。形式検証は意味の正しさの証明ではない。会話側による確認が必要。

入力資料と候補は、確認のため会話側にも返る。完全オフラインの構成ではない。設定、入力、SQLite、生成物、ログ、認証情報を公開リポジトリへ追加しない。この公開ソースに利用者のデータや認証情報は含めていない。

## 更新・登録解除

以前の`OrchestratorMD/apps/orchestrator-local`版を導入済みの場合は、旧フォルダで下記の登録解除を行ってから、新リポジトリのルートで導入手順を実行してください。独自の保存先を引き継ぐ場合は、その場所を`setup_local.py --data-dir`で指定します。

更新前に`service_entry.py --stop`で実行サービスを正常停止し、以下の方法で現在の版の登録を解除する。更新後に依存関係の導入・テスト・登録・起動を行う。自動アップデーターはない。

```powershell
.\.venv\Scripts\python.exe service_entry.py --stop
.\enable-startup.ps1 -Disable
.\.venv\Scripts\python.exe setup_local.py --unregister
```

この導入先と一致するMCPだけを外し、同梱版と一致するSkillをデータフォルダのruntimeへ保全移動する。既存configはバックアップする。別の導入先や利用者が変更したSkillは自動削除せず停止するので、表示内容を確認して手動で整理する。保存済み成果物・inbox・Ollama・モデルは削除しない。解除後はアプリのMCP接続も再起動する。

## 実装と確認

`orchestrator_local/core.py`がジョブ・入力・差分・保存、`routing.py`がLunaの一度限りの振り分け、`service.py`が独立した実行サービス、`worker.py`がOllama生成と中止、`server.py`がMCPの14ツール、`tool_bridge.py`が同じハンドラを呼ぶ補助経路。Skillは`skills/orchestrator-local/SKILL.md`。

テストは偽Ollamaを用いたstdio MCP→worker→確認・保存、再接続、二重依頼、中止、失敗、パス制限、差分原子性を確認する。実モデルの接続確認は別に小さい1件を使い、実験用100件は再実行しない。

公式仕様：[デスクトップMCP](https://learn.chatgpt.com/docs/extend/mcp)、[SkillとMCP](https://developers.openai.com/plugins/concepts/skills)、[Ollama chat API](https://docs.ollama.com/api/chat)。

公開ソースのライセンスは[MIT](LICENSE)。動作確認の範囲は[VALIDATION.md](VALIDATION.md)、構成図は[DESIGN_JA.md](DESIGN_JA.md)を参照。

開発・実験資料は[OrchestratorMD](https://github.com/o0w0v/OrchestratorMD)へ分離しています。このアプリは[分離元のソース](https://github.com/o0w0v/OrchestratorMD/tree/d95881af188056933886d148f0bc0a5ea7c2e664/apps/orchestrator-local)をもとにしています。

標準のデータ分担では、小さな照合はSolに直接渡します。添付と依頼文から仕事の種類が一つに決まる一部の定型作業では、Lunaの分類費を省き、委任先の成果物をSolが確認します。[接続方法と適用条件](docs/ROUTING_JA.md#添付送信時に先に分担を決める開発用ホスト)
