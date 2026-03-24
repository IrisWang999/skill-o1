---
name: chadan-wechat-publisher
description: >
  将已生成的公众号 HTML 通过微信公众号 API 发布，并更新飞书 Bitable 状态。
  触发词："发布公众号"、"推送到公众号"、"publish wechat"、"发布"、"上线"。
---

# 茶蛋内推 - 公众号发布

将 Bitable 中「已生成」状态的记录通过微信公众号 API 创建草稿并发布。

对应总流程的 **步骤 9-10**。

## 前置依赖

- `feishu-doc` skill（读取 Bitable 数据、更新状态）
- 微信公众号配置：`chadan-wechat-publisher/config.json`
- Python 依赖：`chadan-wechat-publisher/scripts/requirements.txt`

## 首次配置

### 1. 填写微信公众号配置

编辑 `chadan-wechat-publisher/config.json`：

```json
{
  "wechat": {
    "app_id": "你的公众号 AppID",
    "app_secret": "你的公众号 AppSecret",
    "author": "茶蛋求职"
  }
}
```

获取方式：微信公众平台 → 设置与开发 → 基本配置

### 2. 安装 Python 依赖

```bash
pip install -r chadan-wechat-publisher/scripts/requirements.txt
```

### 3. 配置 IP 白名单

在微信公众平台 → 设置与开发 → 基本配置 → IP 白名单中，添加执行机器的公网 IP。

## 工作流

### Step 9: 发布到公众号

#### 9.1 读取待发布记录

使用 `feishu-doc` skill 查询 Bitable 中推送状态 = **已生成** 的记录，获取：
- 公众号标题
- 生成的HTML
- 职位编号
- 公司Logo图片URL（用作封面）

#### 9.2 预览确认（推荐）

先用 `--dry-run` 模式预览：

```bash
python chadan-wechat-publisher/scripts/publish_html.py \
  --html-file "output/{职位编号}.html" \
  --title "{公众号标题}" \
  --dry-run
```

检查输出的标题和摘要是否正确。

#### 9.3 创建草稿 & 发布

```bash
python chadan-wechat-publisher/scripts/publish_html.py \
  --html-file "output/{职位编号}.html" \
  --title "{公众号标题}" \
  --author "茶蛋求职" \
  --publish --status
```

**脚本参数说明**：

| 参数 | 必选 | 说明 |
|---|---|---|
| `--html-file` | 是 | 预格式化 HTML 文件路径 |
| `--title` | 是 | 公众号文章标题 |
| `--config` | 否 | 配置文件路径（默认本目录 config.json） |
| `--author` | 否 | 作者名（默认读 config） |
| `--cover-image` | 否 | 本地封面图路径 |
| `--dry-run` | 否 | 仅预览，不调用微信 API |
| `--publish` | 否 | 创建草稿后自动提交发布 |
| `--status` | 否 | 提交后查询发布状态 |

**脚本输出**（JSON）：

```json
{
  "success": true,
  "title": "茶蛋内推 | xxx",
  "draft_media_id": "xxx",
  "publish_id": "xxx",
  "status": { ... }
}
```

#### 9.4 异常处理

| 错误码 | 原因 | 处理 |
|---|---|---|
| `40001` | access_token 无效 | 检查 app_id / app_secret |
| `41005` | 缺少封面素材 | 用 `--cover-image` 指定封面图 |
| `48001` | 无 freepublish 权限 | 保留草稿，手动到公众号后台发布 |
| `45009` | 接口调用超限 | 等待后重试 |

如果账号没有 `freepublish` 权限，去掉 `--publish` 参数，仅创建草稿，然后手动到微信公众号后台发布。

### Step 10: 更新 Bitable 状态

发布成功后：
1. 更新 Bitable 该记录的推送状态 = **已推送**
2. （可选）将 `draft_media_id` / `publish_id` 记录到 Bitable 备注字段

输出确认：
```
✅ 已发布到公众号：
- 标题：{公众号标题}
- 编号：{职位编号}
- draft_media_id：{id}
- publish_id：{id}
- Bitable 状态已更新为「已推送」
```

## 批量发布

如果有多条「已生成」记录需要发布：
1. 逐条执行 Step 9-10
2. 每条之间间隔 3-5 秒（避免微信 API 限流）
3. 某条失败不影响其他记录

## 注意事项

- **发布前必须预览**：先用 `--dry-run` 检查标题和 HTML 内容
- **封面图**：如果 Logo URL 是 `mmbiz.qpic.cn` 域名，脚本会自动下载用作封面；否则需手动指定 `--cover-image`
- **HTML 不会被重新格式化**：脚本直接使用传入的 HTML，不做任何样式转换
- **API 调用限制**：微信公众号 API 有每日调用次数限制，注意不要频繁重试
