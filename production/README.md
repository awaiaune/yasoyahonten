# 八草屋本店 — 本番管理と整理方針

## 現在の稼働コード（2026-12-11 JST）

- 本番: `yasoya-honten-payments` / https://yasoyahonten.awaiaune.com/
- 本番バージョン: `e4b7c071-9636-4101-bda5-018f58938a70`
- `production/storefront-worker.js` SHA-256: `7e7ff60fef0a3ea75897775facf6639e65b2a26429b377fe84e6795eafab813b`
- 管理: `yasoya-honten-admin` / https://admin.awaiaune.com/ ; バージョン `d181d5ab-36ea-44aa-9e26-502fbcccd3cb`。同一稼働版の保存済みコードは `production/admin-worker.js`。
- 本番コードと43バインディングの検証: https://github.com/awaiaune/yasoyahonten/actions/runs/48660319045
- CSS2ファイルと特商法の統合、旧3ルート解除後の再検証: https://github.com/awaiaune/yasoyahonten/actions/runs/48706250906
- 修正用2 Workerの削除をAPIで確認: https://github.com/awaiaune/yasoyahonten/actions/runs/48706943275

## 今後の運用ルール（整理の目標）

1. 原則 main のみ。必要時だけ短期作業ブランチを利用し、完了後に統合・削除する。
2. 本番と管理の2 Workerを維持し、個別CSS・HTML修正のための別Workerを新設しない。
3. デプロイ方法は一つ。設定・秘密情報・D1・R2・KV・DO・ASSETS・管理画面のAccess・決済を保全する。
4. 定常的に使う検証は一つの保守ワークフローに集約する。一回限りの診断やデプロイ定義、旧コードコピーは履歴に退避し、現行ツリーに残さない。永続的に必要なコード・素材・設定の参照は残す。
5. 変更前の差分、実稼働版、公開後の動作を確認し、変更時だけ復旧先を記録する。整理だけを理由にECやデータを作り直さない。

## main一本化の前提条件（未完了）

現行のWorker JSは取得済みだが、完全な再現可能ビルドではない。静的ASSETSの正確な由来と管理Worker、既存バインディングを保全する。旧ルートHTMLや `worker/wrangler.jsonc` をそのまま公開しない。Cloudflare Buildsはユーザー確認時に無効、指定本番ブランチは `production/v53-port-20261031`。mainへ切り替える前に旧フック・トリガー・参照先を整理する。workers.dev旧APIは利用状況確認前に停止しない。

永続アーカイブタグ `archive/pre-consolidation-20261211`（40/40コミットの親を検証済み、アーカイブコミット `a172e2e263268444c71d6d0274f4b2cb98da3690`）。旧診断・デプロイ・記録はこのタグの履歴に退避。全40ブランチの検証済みGit bundle: https://github.com/awaiaune/yasoyahonten/actions/runs/48643787147/artifacts/16454856090 （期限2027-03-10 UTC）。削除前に現時点の各ブランチ先端がアーカイブまたはmainの祖先であることを再確認する。バックアップ確認なしの履歴書き換え・ブランチ削除は禁止。

統合候補PR: https://github.com/awaiaune/yasoyahonten/pull/13 （未マージ）。過去の個別ワークフローは除去し、手動の読み取り専用検証だけを残す。mainへの統合はコード記録の更新であり、デプロイを意味しない。

トップページは15個のCSSを順序保持で /css/home-bundle.css に統合。元のCSSは他ページとの互換のためASSETSに維持。今後トップ専用のCSS修正は統合側と共通スタイルの整合性を確認して行う。

トップページのGoogle Fontsは既存URLをHTMLから直接読み込み、2ドメインへpreconnectする。display=swapと既存の書体・ウェイトを維持。外部取得の失敗時も代替フォントで表示。
