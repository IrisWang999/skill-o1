---
name: chadan-html-generator
description: >
  从飞书 Bitable 读取「待推送」岗位数据，使用 HTML 模板生成茶蛋内推公众号文章，写回 Bitable。
  触发词："生成公众号"、"生成HTML"、"生成推文"、"今天有没有要推的"、
  "generate article"、"generate wechat post"。
---

# 茶蛋内推 - 公众号 HTML 生成器

从飞书 Bitable 读取「待推送」状态的岗位数据，填充 HTML 模板，生成可发布到微信公众号的完整 HTML。

对应总流程的 **步骤 6-8**。

## 前置依赖

- `feishu-doc` skill（读取 Bitable 数据、写回生成结果）
- HTML 模板文件：`茶蛋公众号自动化/template.html`

## 工作流

### Step 6: 读取 Bitable「待推送」记录

使用 `feishu-doc` skill 查询 Bitable，支持两种触发：
- 查询所有「推送状态 = 待推送」的记录（批量模式）
- 用户指定职位编号 → 按编号查询单条

如果没有待推送记录，告知用户并结束。

### Step 7: 读取模板 & 数据填充

#### 7.1 读取 HTML 模板

模板文件路径：

```
~/Library/Mobile Documents/iCloud~md~obsidian/Documents/IrisW+/AI/茶蛋公众号自动化/template.html
```

#### 7.2 占位符替换

模板使用 `{{PLACEHOLDER}}` 格式，需替换为实际数据：

| 占位符 | 数据来源（Bitable 字段） | 格式说明 |
|---|---|---|
| `{{COMPANY_LOGO_URL}}` | 公司Logo图片URL | 直接替换为 URL 字符串 |
| `{{JOB_TITLE}}` | 职位名称 | 纯文本 |
| `{{JOB_ID}}` | 职位编号 | 纯文本 |
| `{{LOCATION}}` | 工作地点 | 纯文本 |
| `{{RESPONSIBILITIES_HTML}}` | 工作职责 | 需转为 HTML `<p>` 标签 |
| `{{REQUIREMENTS_HTML}}` | 能力要求 | 需转为 HTML `<p>` 标签 |
| `{{LANGUAGE_REQ}}` | 语言要求 | 纯文本 |
| `{{BENEFITS_HTML}}` | 福利待遇 | 需转为 HTML `<p>` 标签 |
| `{{ABOUT_COMPANY}}` | 关于公司 | 纯文本（一段） |
| `{{ABOUT_POSITION_HTML}}` | 关于岗位 | 需转为 HTML `<p>` 标签 |
| `{{WHO_FITS_HTML}}` | 适合谁 | 需转为 HTML `<p>` 标签，含加粗总结 |
| `{{TOPIC_TAGS_HTML}}` | 话题标签 | 需转为微信话题链接 HTML |
| `{{DEADLINE}}` | 截止时间 | 格式：YYYY 年 M 月 D 日 |

#### 7.3 数据转换规则

**多行文本 → HTML `<p>` 标签**

每行文本转为一个 `<p>` 标签，保持 tab 缩进：

```
输入：
- 跨境项目协同：与中东及其他海外团队密切合作
- 行业研究与洞察：跟踪行业趋势、市场变化

输出：
				<p>
					- 跨境项目协同：与中东及其他海外团队密切合作
				</p>
				<p>
					- 行业研究与洞察：跟踪行业趋势、市场变化
				</p>
```

**「适合谁」加粗处理**

`**text**` 标记转为 HTML：

```
输入：
一句话总结：**这是一个xxx的岗位。**

输出：
		<p>
			一句话总结：<span textstyle=""><strong>这是一个xxx的岗位。</strong></span>
		</p>
```

**话题标签 → 微信 topic_link HTML**

常用标签及 topic-id 映射：

| 标签 | topic-id |
|---|---|
| #求职 | mn32m04n-u98vdd |
| #招聘 | mn32m04n-pq7hh3 |
| #内推 | mn32m04n-wpzwbh |
| #茶蛋求职 | mn32t541-4vznq3 |
| #出海 | mn32m04n-oigp9k |
| #外企 | mn32m04n-6id18f |
| #remote | mn32m04n-0ofkeq |
| #咨询 | mn32tehi-eb0q7z |
| #VC | mn32tift-fatygl |
| #投资 | mn32u2v6-qlwvl7 |

单个标签的 HTML 格式：

```html
<a class="wx_topic_link" topic-id="{topic-id}" style="color: #576B95 !important;" data-topic="1" data-recommend="">#{标签名}</a>&nbsp;
```

未在映射表中的标签：直接用纯文本 `#{标签名}` 输出。

**截止时间格式化**

`2026-04-30` → `2026 年 4 月 30 日`

### Step 8: 输出 & 写回 Bitable

1. **质量检查**（生成后自动执行）：
   - [ ] 所有 `{{` 占位符已被替换（不应有残留）
   - [ ] 公司 Logo URL 不为空
   - [ ] 截止时间已格式化为中文
   - [ ] HTML 标签闭合正确

2. **保存本地文件**：`茶蛋公众号自动化/output/{职位编号}.html`

3. **写回 Bitable**：
   - 将完整 HTML 写入「生成的HTML」字段
   - 更新推送状态 = **已生成**

4. **输出确认**：
```
✅ 公众号文章已生成：
- 标题：{公众号标题}
- 编号：{职位编号}
- 本地预览：茶蛋公众号自动化/output/{职位编号}.html
- Bitable 状态已更新为「已生成」

下一步：使用 chadan-wechat-publisher 发布到公众号
```

## 注意事项

- **不要修改模板的固定部分**：只替换占位符，不要改动样式或结构
- **保持缩进**：模板使用 tab 缩进，生成的 `<p>` 标签也要保持对齐
- **HTML 实体**：文本中的 `&` 需转义为 `&amp;`，`<` 转为 `&lt;`，`>` 转为 `&gt;`
- **图片 URL**：只接受 `mmbiz.qpic.cn` 域名的链接，其他域名在公众号中不会显示
- **批量处理**：如果有多条待推送记录，逐条生成，每条独立处理错误
