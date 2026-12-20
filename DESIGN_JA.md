# Orchestrator Localの構成

```mermaid
flowchart TD
    U[ユーザーの依頼・元資料] --> C[会話側: 必要な条件だけ整理]
    C --> ON{ローカル分担 ON・対象の作業か}
    ON -->|OFF・今回は使わない・対象外| D[会話側で成果物を作る]
    ON -->|対象| P{元資料と出力から分担候補が残るか}
    P -->|なし| D
    P -->|あり| L[Luna lowで分類し、アプリが実績と照合]
    L -->|LUNA_REVIEW| W[Luna mediumでデータ作成]
    W --> CANDIDATE
    L -->|SOL_DIRECT| D
    D --> SAVE[データ・共有文・ソースを版別に保存]
    L -->|GEMMA_DIRECT| MCP[MCP またはSkill補助経路]
    L -->|SOL_DESIGN_GEMMA| DESIGN[会話側: 接続・担当境界だけ設計]
    DESIGN --> MCP
    MCP --> DB[(SQLite: 依頼・入力・状態)]
    DB --> SERVICE[会話の接続から独立した実行サービス]
    SERVICE --> GEMMA[既存Ollama / Gemma4 26B]
    GEMMA --> CANDIDATE[候補JSON: まだ採用しない]
    CANDIDATE --> REVIEW[同じ会話側が元資料で確認]
    REVIEW -->|採用可| ORIGINAL[ACCEPT: 原物を採用]
    REVIEW -->|利用に支障がある誤り| PATCH[PATCH: before/afterが一致する差分]
    ORIGINAL --> SAVE
    PATCH --> SAVE
    REVIEW -->|不足・直し切れない| HOLD[未解決を伝える]
    SAVE -->|コード案の場合| COPY[Codexが作業先へ反映・起動・テスト]
```

Luna lowは最初の振り分けだけを担当する。独立したCloud Reviewerは追加しない。会話側のモデルは利用者がアプリで選んだモデルなので、プログラムがその会話をSolへ切り替えるものではない。会話側がSolならSolが軽い確認を行う。

`core.py`が入力制限・JSON/schema検証・差分・保存、`server.py`がMCPの13ツール、`service.py`が一重起動とジョブ実行、`worker.py`がOllama接続と中止を担当する。Local候補にshell・ファイル操作・tool実行権限は渡さない。

`routing.py`は分類が必要な場合に既存のChatGPTログイン済みCLIでLuna lowを1回呼ぶ。外側の自動retryやツール実行はせず、元入力・応答・usage metadataを保全する。既存SQLiteの`routing_records`に同じ依頼キーの処理を記録し、再接続でも二重に振り分けない。失敗・中断・過大な入力は通常処理へ戻し、未計測消費を0にしない。OFFと会話での利用辞退はLunaも呼ばない。詳しい条件と測定の限界は[自動分担の説明](docs/ROUTING_JA.md)を参照。

元依頼・必要な条件は短い`inputs.work_contract`としてGemmaと確認側へ同じ内容を渡す。確認側は候補と元資料・同じdata_schemaを直接読み、使える原物を採用する。依頼にない条件や文体の好みで再生成しない。証跡IDを求める時は起点を含むか・参照順を作成前に明確にする。

データ作業は`routing_id`を使って振り分け時の資料を再利用する。Lunaは`start_luna_job`、Gemmaは`start_job`、コード案は`start_code_job`を使います。コード案は事前指定した相対パスと内容だけを受け取り、採用時にresult内の`source/`へ書き出します。`code_artifact.py`が絶対パス・親への逸脱・Windows予約名・重複・ファイルとディレクトリの衝突を拒否します。会話側のCodexが確認後に作業先への反映・起動・テストを行います。

シェルを使えないときも、MCPの`get_skill_instructions`で接続先に同梱されたSkill本文・版・SHA-256を取得できる。引数はなく、任意のパスは読めない。

専用ツールが会話に公開されない場合は、Skillの`call_tool.ps1`がセットアップ済み`tool-launch.json`を読み、Runtimeの`call`モードから同じFastMCPハンドラを呼びます。ON/OFFや保存ロジックを別実装せず、引数はJSONファイルで渡します。シェルのない会話はこの補助経路を使えません。

元依頼と入力は固定して保存する。同じrequest_keyと入力の再送は同じジョブを返す。候補と保存結果はhashで識別し、古いhashや一致しないbefore、重複・親子の差分、出力形式違反を採用しない。追加修正は新しいresult版へ保存する。

実行サービスはMCP stdio processの子として起動しない。Windowsのクライアントがstdioの子processを終了しても作業を継続できるように、別起動とする。OS再起動などで実行が中断した場合はINTERRUPTEDとし、自動再生成しない。ログイン自動起動は利用者が選んだ場合だけ登録する。

JSON/schemaやCSV列の検証は形式確認であり、業務上の正しさの判定は会話側に残る。会話側の最終確認も誤り得る。研究用100件の結果や、別に公開したRust開発用のRouter/Workerを、そのままこの業務アプリの保証とは扱わない。

## GUIと配布版

`gui.py`は初回設定・ホーム・作業履歴の画面を提供し、時間のかかる処理は別スレッドで行う。`desktop.py`が`installation.py`の設定/接続登録、既存サービスの一重起動、同じStoreの履歴/中止/成果物を利用する。画面の開閉や状態確認では生成せず、候補をGUIから自動採用しない。

Windows配布版はPython同梱のフォルダ形式。`OrchestratorLocal.exe`は画面と非表示サービス、`OrchestratorLocal.Runtime.exe`はMCPのstdio接続を担当する。設定とユーザーデータは配布フォルダの外に置き、`skills`とサンプルは明示した公開リソースだけを同梱する。

## ローカル分担のON/OFF

主画面は中央の大きな電源ボタンと状態を表示し、設定・履歴は「詳細」へ折りたたむ。ONは緑のリング、OFFはグレーにし、文字でも状態を表示する。クリックとEnter/Spaceで同じ切り替え処理を呼び、永続設定の確認後に表示を更新する。ONは対応する作業への分担許可で、すべての依頼をGemmaへ強制する設定ではない。「今回は使わない」という会話の指示をSkillが優先する。

許可は既存のジョブDBの`local_control`に保存し、初期値はOFF。`start_job`の受付時に読み直し、Storeの新規作成トランザクション内とworkerのclaimトランザクション内でも確認する。接続済みMCPや別のStoreも同じ状態を参照する。OFF前にRUNNINGとなった作業は継続できるが、QUEUEDの作業は開始しない。再度ONで待機を再開する。成果物の確認・保存・追加修正はOFFでもできる。

OFFはプロセスの強制終了やSkillの削除を行わない。ONにするときは接続先の一致と、サービスの`control_version=1`を確認する。旧版の制御非対応サービスが起動している場合は自動でONにせず、セットアップで移行する。

## 案内付きインストールと更新

Setup.exeは同梱ZIPと全ファイルのSHA-256を確認し、利用者のLocalAppData配下の版別フォルダへ展開する。同じ版の異なるファイルは上書きしない。スタートメニューの起動先を作り、アプリ内の「次へ」で進むセットアップを開く。Pythonは同梱し、管理者権限・モデルダウンロードは不要。

`setup_flow.py`はCodexに登録された既存接続を起点に、保存先とモデル環境を引き継ぐ。旧版の公開コマンド形式とSkill原本または導入記録のhashが一致する場合だけ更新する。旧版コードを実行せず、無関係な接続・利用者が変更したSkillは上書きしない。旧設定・Skill・自動起動を保全して更新し、途中失敗では変更した設定を復元する。待機中・実行中の仕事がある場合は更新しない。

セットアップ後は分担OFFで実行サービスを起動する。Codexの接続切り替えには再起動と新しい会話が必要で、完了画面にその手順を表示する。日常のON/OFFには再起動は不要。
