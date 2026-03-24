---
name: chadan-auto
description: >
  茶蛋内推公众号全流程自动化：从飞书收稿 → 解析录入 → 群确认 → 生成 HTML → 发布公众号。
  触发词："茶蛋推送"、"茶蛋内推"、"推送岗位"、"发公众号"、
  "新岗位来了"、"帮我发一条内推"、"今天有没有要推的"。
---

# 茶蛋内推 - 公众号全流程自动化

端到端的岗位内推发布系统：飞书收稿 → 结构化解析 → Bitable 管理 → HTML 生成 → 公众号发布。

## 系统架构

```
飞书群收稿 → [chadan-draft-parser] → Bitable(待确认)
                                         ↓
                               飞书群发确认摘要
                                         ↓
                              群回复"没问题"
                                         ↓
                               Bitable(待推送)
                                         ↓
             每日定时 → [chadan-html-generator] → Bitable(已生成)
                                                      ↓
                        [chadan-wechat-publisher] → 公众号发布
                                                      ↓
                                              Bitable(已推送)
```

## 状态机

| 状态 | 含义 | 触发条件 |
|---|---|---|
| 待确认 | 草稿已解析录入，等待人工确认 | chadan-draft-parser 完成录入 |
| 待推送 | 已确认，等待生成 HTML 并推送 | 飞书群回复确认关键词 |
| 已生成 | HTML 已生成并写回 Bitable | chadan-html-generator 完成 |
| 已推送 | 已发布到公众号 | chadan-wechat-publisher 完成 |

## 前置依赖（外部 skill）

| skill | 用途 |
|---|---|
| `feishu-doc` | 读写飞书 Bitable（核心数据库操作） |
| `feishu-drive` | 下载飞书群中的 txt/docx 附件 |
| `feishu-chat-history` | 读取飞书群消息（获取草稿 / 监听确认回复） |
| `feishu-send-file` | 发送文件到飞书群 |
| `docx` | 解析 .docx 文件 |

## 飞书 Bitable 配置

- **App Token**: `{需要填写}`
- **Table ID**: `{需要填写}`
- **飞书群 Chat ID**（用于推送通知）: `{需要填写}`

## 完整工作流（10 步）

### 阶段一：收稿 & 录入（步骤 1-4）

> 使用子 skill：`chadan-draft-parser`

当用户在飞书群发送岗位草稿（文本 / txt / docx），或直接粘贴给 agent 时触发。

**步骤 1** - 获取草稿内容
- 飞书群消息 → 直接读取
- txt/docx 附件 → 下载解析
- 用户粘贴 → 直接使用

**步骤 2** - 解析草稿，提取结构化字段
- 提取：公司名称、职位名称、工作地点、工作职责、能力要求、语言要求、福利待遇、截止时间
- AI 生成：职位编号、公众号标题、关于公司、关于岗位、适合谁、话题标签

**步骤 3** - 录入飞书 Bitable 数据库
- 写入所有字段
- **推送状态 = 待确认**

**步骤 4** - 发送确认摘要到飞书群
- 输出岗位确认摘要卡片
- 等待人工确认

### 阶段二：确认（步骤 5）

> 使用子 skill：`chadan-draft-parser`（确认处理部分）

**步骤 5** - 群确认回复
- 监听飞书群中的确认关键词：`没问题`、`OK`、`ok`、`可以`、`确认`、`通过`、`没问题了`
- 收到确认后 → 更新 Bitable 推送状态 = **待推送**
- 如果收到修改意见 → 根据反馈更新 Bitable 记录，重新发送确认摘要

### 阶段三：生成 HTML（步骤 6-8）

> 使用子 skill：`chadan-html-generator`

建议每天固定时间（如早上 9:00）执行，或手动触发。

**步骤 6** - 读取「待推送」记录
- 查询 Bitable 中推送状态 = 待推送的所有记录

**步骤 7** - 用 HTML 模板 + 数据填充生成完整公众号 HTML
- 读取模板文件 `template.html`
- 替换所有占位符
- 质量检查（无残留占位符、标签闭合正确）

**步骤 8** - 写回 Bitable
- 将生成的 HTML 写入「生成的HTML」字段
- 同时保存本地文件到 `output/` 目录
- 更新推送状态 = **已生成**

### 阶段四：发布（步骤 9-10）

> 使用子 skill：`chadan-wechat-publisher`

**步骤 9** - 公众号发布
- 从 Bitable 读取「已生成」状态的记录
- 取出「生成的HTML」和「公众号标题」
- 通过微信公众号 API 创建草稿 → 提交发布

**步骤 10** - 更新状态
- 发布成功后更新 Bitable 推送状态 = **已推送**
- 记录 `publish_id` 等发布信息

## 子 skill 文件结构

```
茶蛋公众号自动化/
├── SKILL.md                          ← 你正在读的这个文件（总编排）
├── template.html                     ← 公众号 HTML 模板
├── chadan-draft-parser/
│   └── SKILL.md                      ← 草稿解析 + Bitable 录入 + 群确认
├── chadan-html-generator/
│   └── SKILL.md                      ← HTML 生成 + 写回 Bitable
├── chadan-wechat-publisher/
│   ├── SKILL.md                      ← 公众号 API 发布
│   ├── config.json                   ← 微信 app_id / app_secret
│   └── scripts/
│       ├── publish_html.py           ← 发布脚本（接受预格式化 HTML）
│       └── requirements.txt
└── output/                           ← 生成的 HTML 本地预览文件
```

## 使用场景 & 触发指南

| 用户说… | 触发 skill | 执行步骤 |
|---|---|---|
| "新岗位，帮我录一下" + 草稿 | chadan-draft-parser | 1→2→3→4 |
| "群里确认没问题了" | chadan-draft-parser（确认） | 5 |
| "帮我生成今天要推的公众号" | chadan-html-generator | 6→7→8 |
| "发布到公众号" | chadan-wechat-publisher | 9→10 |
| "推送岗位" / "帮我发一条内推" | 全流程 | 1→10（按阶段推进） |
| "今天有没有要推的" | chadan-html-generator + publisher | 6→10 |

## 注意事项

- **公司 Logo**：需手动上传到微信公众号素材库获取 `mmbiz.qpic.cn` 域名 URL，目前无法自动化
- **每日批量推送**：步骤 6-10 可以批量处理多条「待推送」记录
- **发布前检查**：步骤 9 默认先 `--dry-run` 预览，确认无误后再正式发布
- **异常处理**：任何步骤失败不会影响 Bitable 中其他记录的状态
