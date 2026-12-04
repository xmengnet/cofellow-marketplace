# CoFellow 插件市场

CoFellow 官方插件市场的静态站点与插件包。客户端在「商店 → 添加 → 添加插件市场」
里填入目录地址即可接入：

```text
https://xmengnet.github.io/cofellow-marketplace/plugins/marketplace.json
```

## 怎么改

**只改 `marketplace.config.json`，不要手写目录。** 提交并推送到 `main` 后，
GitHub Actions 会自动构建站点并部署到 GitHub Pages。

```jsonc
{
  "name": "cofellow-official",
  "description": "CoFellow 官方插件市场（云端，随插件独立更新）",
  "featured": ["cofellow-git", "github"],       // 商店「推荐」分组，顺序即展示顺序
  "plugins": [
    {
      "name": "cofellow-git",
      "version": "0.1.0",
      "displayName": "CoFellow Git 工作流",
      "category": "developer-tools",
      "description": "……",
      "componentTypes": ["skill"],
      "publisherType": "official",
      "package": "cofellow-git-0.1.0.zip",      // packages/ 下的包，CI 计算 SHA256
      "icon": "icons/cofellow-git.png",          // icons/ 下的图，或外部绝对 URL
      "homepage": "https://example.com",
      "tags": ["git", "commit", "branch"]        // 商店搜索与展示用
    },
    {
      "name": "github",
      "version": "0.1.4",
      "displayName": "GitHub",
      "category": "developer-tools",
      "description": "……",
      "componentTypes": ["skill"],
      "publisherType": "official",
      "url": "https://cdn-zcode.z.ai/zcode/official-plugin/plugins/github/0.1.4/plugin.zip",
      "sha256": "……"                              // 外部托管的包必须登记哈希
    }
  ]
}
```

- **仓库内托管**：把 ZIP 放到 `packages/<name>-<version>.zip`，配置里写
  `package`；构建时自动计算 SHA256 并复制到站点。
- **外部托管**：配置里写 `url` 与 `sha256`，构建只登记地址，不下载第三方包。
- 包文件名、配置版本、`name` 三者必须一致；`packages/` 里不允许有未登记的包，
  否则构建失败——避免发布死文件或版本漂移。
- **图标**：`icon` 写仓库内的 `icons/<name>.png` 时，构建会把它复制到站点
  `plugins/icons/` 并改写成绝对 URL；写 `https://…` 则只登记地址、不搬运素材。
  `icons/` 同样不允许有未登记的图，否则构建失败。
- **展示字段**：`homepage` / `repository` / `license` / `tags` / `examplePrompts`
  会同时写进条目顶层与 `listing`——官方 ZCode 目录读顶层，CoFellow 客户端读
  `listing`，两端接同一份目录都能显示。
- `tags` 会同时输出 `keywords` 与 `tags` 两个键：官方目录用 `keywords`。

## 本地预览

```bash
python3 scripts/build_marketplace.py --out _site
python3 -m http.server -d _site 8080
# 打开 http://localhost:8080
```

自定义站点根地址（例如切换域名）：

```bash
python3 scripts/build_marketplace.py --out _site --base-url https://cofellow.liyp.cc
```

CI 使用仓库变量 `MARKETPLACE_BASE_URL`，默认
`https://xmengnet.github.io/cofellow-marketplace`；域名就绪后只需在
**Settings → Secrets and variables → Actions → Variables** 修改它。

## 目录结构

```text
marketplace.config.json   唯一需要手改的文件
packages/                 仓库内托管的插件包（<name>-<version>.zip）
scripts/build_marketplace.py  站点生成脚本（仅标准库）
.github/workflows/pages.yml   push 到 main 自动构建并部署
_site/                    构建产物（CI 生成，不入库）
```

## 发布新版本

1. 用 CoFellow 仓库的 `make marketplace` 生成新的插件包；
2. 把新的 `<name>-<version>.zip` 复制到 `packages/`，删除旧包；
3. 更新 `marketplace.config.json` 中对应条目的 `version`（以及描述/推荐位）；
4. 提交推送，等待 Actions 的 `Build and deploy marketplace` 完成。
