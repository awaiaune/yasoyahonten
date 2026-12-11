# 八草屋本店

本番ショップ: https://yasoyahonten.awaiaune.com/
管理画面: https://admin.awaiaune.com/

現在の運用・稼働版・履歴の保存方法は [production/README.md](production/README.md) を参照。

- `production/storefront-worker.js` : 本番Workerの検証済み稼働コード
- `production/admin-worker.js` : 現在の管理Workerと同じ版の保存済みコード
- `production/consolidation-release.json` : 公開ファイルの検証基準
- Actions: 手動の読み取り専用本番検証のみ

**注意:** ルートに残る旧HTML/CSS/JSおよび `worker/` は旧世代のコード。現在の本番の完全なASSETSを取得できるまで保全している。これらをそのままデプロイしないこと。Cloudflare Buildsは無効のまま維持し、実稼働設定・全ASSETS・データ接続を確認するまで自動デプロイを再開しない。

過去の全40ブランチと一時作業はアーカイブタグ `archive/pre-consolidation-20261211` に保存済み。新規の常設ブランチや修正専用Workerを増やさない。
