# 公開サイト全体の静的化（2026-12-14）

## 範囲と現行版
- 本番ドメイン・URL・デザイン・商品情報は維持。既存の本番 Worker と管理 Worker の2個構成を維持する。
- 12/11保存版 `production/storefront-worker.js` は書き換えない。ビルド時にハッシュを確認し、差分を適用して別ファイルの候補を生成。
- `/`、`/products`、サイトマップの全公開商品詳細、STORY、CONTACT、特商法、プライバシーポリシー、robots.txt、sitemap.xml を一括生成・保存する。旧正規化URLは既存のルールを維持。
- 管理、在庫、価格・購入可否の最終確認、決済、注文、商品画像APIは従来通り。HTMLに表示する価格や商品情報は管理画面ホームの「サイトを更新」を押した時に一括更新する。下書き保存・商品公開操作だけでは静的HTMLは変わらないため、公開・販売停止・掲載変更後は必ずサイト更新を実行する。定期生成・時間による失効はなし。購入時は従来APIで現行価格・在庫・販売可否を確認する。
- 通常のCSS/JS/画像ファイル取得ではD1照合を省略する。ただし管理JS、設定JS、APIは従来経路。HTMLに含まれる商品画像APIは引き続き動的。
- R2に全ページを単一オブジェクトとして保存し、生成に失敗した場合は直前の版を保持。管理画面の公開情報が生成中に変わった場合は公開しない。R2条件付き書き込みで競合を防ぐ。内容が同じ場合は書き込みを省略する。管理者認証とdraft権限を要求する。100 URL・8 MiBを超える規模になった場合は保存形式を見直す。

## 事前検証
Node 22以上で次を実行:
```sh
node production/ssg/build-static-storefront.mjs --test-only
node production/ssg/build-static-storefront.mjs
```
生成先: `production/storefront-worker.static-candidate.mjs` と `production/admin-worker.static-candidate.mjs`。管理UIは既存管理Workerの保存版から生成する。ソースハッシュ・差し替え位置・構文を検証。生成ファイルを旧版に上書きしない。モック検証は実際のCloudflare R2/ASSETSの動作を保証しない。

## 本番を変更する前の必須条件
1. Cloudflareで現在のアクティブなバージョン・全バインディング・既存トリガー・ASSETS・D1/R2/KV/DO・ルート・認証・秘密情報の設定を確認し、復旧用バージョンIDを記録。保存済み12/11コードと実稼働が違う場合は差分を確認し、候補を作り直す。
2. 専用の非公開R2バケットを1個作成し、既存本番 Worker の `STOREFRONT_SNAPSHOTS` としてバインド。商品画像バケットとは分ける。追加のWorker・ドメイン・公開R2 URLは不要。
3. Cloudflareの既存のバージョンアップロード手段で候補モジュールを登録。既存ASSETSを保持すること。既存全バインディングや設定を置換する不完全なwrangler設定でデプロイしない。従来のビルド自動化は無効のまま。既存43バインディング等に加え上記バインディングを維持できることが条件。
4. `STOREFRONT_STATIC_BUILD=1`、`STOREFRONT_STATIC_READ=0`。Cronは追加しない。既存管理Workerの実稼働版と設定・ASSETSも照合し、管理候補を既存の管理Workerに反映。ホームの「サイトを更新」を押す。既存のAccessとサービスバインディングを維持する。この段階は公開HTMLの静的配信は無効。
5. 管理画面の成功表示、R2の `public-storefront/v1.json` を確認。実際のサイトマップ全URLと4情報ページ、正規URL、HTTP status、Content-Type、noindex、リンク・画像・価格・商品説明・デザイン・在庫の表示・カート・購入可否を比較。R2のオブジェクト作成が失敗した場合はREADを有効にしない。既存ページに不整合・404等があれば原因を直す。
6. 全ページのスナップショットが検証できた時点で一括して `STOREFRONT_STATIC_READ=1`。トップだけ先行公開しない。
7. 一般UAと疑似Googlebot UAで全URLのGET/HEAD、canonical、robots、sitemap、HTML本文、レスポンスヘッダ `X-Yasoya-Storefront: static-snapshot` と生成時刻、旧URLの301を確認。モバイルブラウザでカート操作と決済直前までを確認。管理画面で商品変更後に「サイトを更新」を押すと反映され、変更がなければ書き込みが省略されることを確認。販売停止・公開終了時の反映も確認。実購入を無断で実施しない。Google Search Consoleの公開URLテストを使用し、実際のGooglebotの取得も別に確認。
8. 最後にSearch Consoleでサイトマップと正規URLの登録をリクエスト。静的化だけで登録が保証されるものではない。

## 障害時の復旧
- READ=0: 即時に従来の動的配信。BUILD=0: 管理画面からの生成停止。必要なら既存バージョンへロールバック。
- R2が一時的に利用できない、または保存版が無効なときも従来の動的配信へ自動フォールバック。生成失敗はログ確認。古い表示に依存せず決済APIの現行価格・在庫判定を維持。
- 本番検証まで完了しないうちは現行版コード・管理画面・ASSETS・DB・旧バージョンを削除しない。

## 現時点
このブランチは改修候補。Cloudflare直接権限および本番ASSETS全体の取得手段がこの実行環境にないため、実際のバージョンアップロード、R2バインド、管理UIの反映、実機検証、公開切替は未実施。

## 2026-12-14 本番反映準備結果
- GitHub Actions の Node 22 実行でモックテスト・元モジュールのハッシュ照合・公開/管理候補の生成および構文チェックが成功。成果物: https://github.com/awaiaune/yasoyahonten/actions/runs/49207786187/artifacts/16715620663
- 現行の公開/管理バージョンは保存版と一致し、稼働割合100%、既存バインディング43件/6件、ASSETSありを読み取り専用で照合済み。
- 既存CloudflareトークンはR2一覧・専用バケット取得・作成に403を返した。専用の非公開バケット名 `yasoya-storefront-snapshots` をダッシュボードで作成することが次の前提。検証ログ: https://github.com/awaiaune/yasoyahonten/actions/runs/49208084865 。本番Workerとデータは未変更。バケット作成試行はCIから除去し、読み取り専用に戻した。

## 2026-12-14 本番候補の稼働確認
- ユーザーが専用R2バケットを作成後、両既存Workerの保存済みコードと実稼働モジュールをバイト単位で照合。既存のバインディング・ASSETS・設定を継承して新バージョンをアップロードし、照合後に100%へ反映。
- 公開: `6e1f4939-ac57-4b38-a2cf-45b6f56b0add` / SHA-256 `43bf5ccef67d9be832a498db0b5bb8bd571f0b49b7ffe07eb4f044c8ad7ae25e`（43件を保持、R2と制御フラグ3件追加）。管理: `a8487d52-ce80-4ef9-a5c4-32f67b373587` / SHA-256 `cf0d0957a2da6688dbdcb4b06e77e286815747fb58ef207cda210c492deefb65`（6件保持）。旧版への復旧IDは上記記録の通り。
- READ=1、BUILD=1。初回生成前は従来の動的配信へフォールバックし、管理者が初回更新に成功すれば一括切替される。公開ページ・canonical・疑似Googlebot UA・決済関連の公開応答・管理認証を比較し正常。購入・DB更新は未実施。実際の管理UIのログインと初回R2書込は未確認。
- 実行結果: https://github.com/awaiaune/yasoyahonten/actions/runs/49208915696 。一回限りのデプロイトリガーは削除済み。
- 次: 管理画面ホームの「サイトを更新」を押し、成功後に全ページの `X-Yasoya-Storefront: static-snapshot`、R2配信、商品情報とカート等を確認する。公開確認後、現行稼働版の正本と運用記録をmainに統合する。上部の未デプロイ記述は従来の計画段階の記録であり、この節が最新。

## 2026-12-14 15:25 JST 初回生成・管理UI最小化の検証
- ユーザーが管理画面から初回更新成功を報告。公開スナップショット日時 2026-12-14T06:20:28.180Z。4正規URL、4情報ページ、robots.txt、sitemap.xml の静的配信を実環境で確認。74関連リソース全件成功。一般UAと疑似GooglebotのHTML一致、正規URL・旧URL転送・廃止商品410・決済noindex・動的catalog API正常。 https://github.com/awaiaune/yasoyahonten/actions/runs/49226716653
- 管理画面は機能追加に必要な最小限のUIだけとし、依頼のない見出し・説明文・装飾的テキストは追加しない。「今日のお店」という完全一致の見出しとサイト更新の初期説明文を除去するコードを反映。管理Worker現行版 `1e552f3d-59a0-40d5-9dd5-5f77eae91acb`、SHA-256 `cef7c4189e8037f6628c81600fe28adad7d0d7420e72ba6ecb8ae15af1fd044c`。既存6バインディング・Access・公開Workerを保持。ログ https://github.com/awaiaune/yasoyahonten/actions/runs/49226798805 。認証後のDOM表示は所有者による再読込確認が必要。
- 一回限りのデプロイトリガーは再度除去。Googleの実クロール・インデックス登録は未確認。現行の検索対象4URLをSearch Consoleで公開URLテスト後に各1回登録リクエストする。
