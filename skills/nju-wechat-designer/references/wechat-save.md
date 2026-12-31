# 微信图文保存前检查和保存后对照

在交付微信公众号可粘贴正文，或排查从秀米复制到微信后出现空白、点击失效、图层错位时使用。只研究样式时不需要登录或写入草稿。排版交付沿用用户选择的载体，检查器作为独立文件，不能把检查器、控制按钮或脚本放进文章。

## 操作

1. 先按 [HTML 检查与优化](html-workflow.md) 对将写进剪贴板的片段运行微信官方结构检测、wechat-layout 和本号保存预检。下方 Node.js 18+ 的命令只补充本号风险与回读对照，不能代替前两项。
2. 读报告时先看高风险写法及具体位置，设计绕开依赖的方案。再核实缩放、切换、首帧占位和手机触控。未验证的写法列为待核对。无高风险命中只说明未命中当前规则。
3. 有保存后网页时，第二个输入放同一版保存重开后的预览 HTML。核查交互区域的图片、路径、动画触发、变换和媒体顺序，确认未选错版本。常规回读优先用[当前客户端的内置浏览器](clients.md)，沿用它提供的本机现有内核，只打开[隔离的本地预览](reader-guide.md)。仅在排查开合或复杂切换故障等网页问题或用户明确要求时，才对保存后正文执行[双内核交互测试](browser-check.md)（`--dual`）。在 Mac 上预先说明可能打开 Safari。不要把本地模拟稿称作微信回读。不要把临时链接、账号参数或带站点脚本的原始网页打包。
4. 在浏览器用安全的本机副本测首屏、每个热区、重复翻页、快速切换和闲置画面。动画的数量不变时仍须比对显示和定位。文章保存证据、手机显示证据分开记录。

~~~sh
node scripts/wechat_preflight.cjs "正文.html"
node scripts/wechat_preflight.cjs "复制页.html" "保存后的文章预览.html" --json
~~~

命令行返回 0 表示没有命中已知高风险且未发现重要变化，仍可能有复核项。1 表示命中高风险或重要变化。2 表示输入错误或对应关系有疑问，包括元素数量改变，需要查看报告。脚本不执行输入文件的脚本。可识别本工具的单按钮复制页、文颜正文、微信预览的 js_content 和普通 HTML 片段。带自定义脚本生成正文的页面请先导出正文。

## 证据怎样使用

- [微信公众平台前端团队](https://github.com/wechatjs) 的 [结构检测规范](https://github.com/wechatjs/verify-article-structure-spec/blob/main/verify_article_structure.md) 和 [检测器](https://github.com/wechatjs/verify-article-structure-spec/tree/main/cli) 用于排查宽度、裁切、嵌套、触发方式等结构问题。离线网页调用 verify-article-structure 0.2.41 的浏览器版，图片以原比例占位，不加载外链。它没有覆盖服务端全部删改。
- 有意的横向滑动在逐页检查边界和链接后，按规范 1.4.4 在必要范围内标记 data-ignore-width。离线页会额外移除标记复测。不得对普通正文整体豁免。规范 2.1 针对单子节点、同名同样式的连续冗余嵌套，不能看到 16 层 SVG 就判断违规。
- [wechat-layout 校验器](https://github.com/Greatbeing/wechat-layout/blob/c4d77769cde7928b127b9438352653a92ae2d51a/skill/scripts/validate.py#L64-L69) 的 F09 与 [草稿回读记录](https://github.com/aiworkskills/wechat-article-skills/blob/main/skills/aws-wechat-article-formatting/references/wechat-html-constraints.md#L111-L121) 都提示含算式的整个样式声明有丢失风险。[SVG 保存样本](https://github.com/AAAAAnson/mbeditor/blob/350f250b9fa8443517694598b24b638b96c67894/docs/research/wechat-svg-truth-table.md) 和 [另一份草稿回读](https://github.com/Jane-xiaoer/xiaoer-wx-svg/blob/main/docs/wechat-svg-rules.md) 可辅助判断引用失效。区分接口草稿、网页粘贴、保存重开和真机显示。
- 本号六组脱敏对照的[计数和结论](wechat-save-cases.json)用于本地回归。两个版本合计 3 条含 calc 的平移声明在存稿中不见了。普通 scale、SVG 属性 transform 和 animateTransform 都有保留样本。CSS 的 transform、SVG 同名属性和 SMIL 动画是三种不同机制，不能一律删除。另一版中，控制 pointer-events 的动画消失，静态触控属性保留。早期 78 条含负整数百分比的 SVG margin 简写消失，160 条小数样本保留。不要把换成小数当作通用解决方法。
- 避免交互依赖跨元素 ID、仅 xlink:href 或只触摸触发。在秀米里可用的组件导出到微信时需另检。[全量读取](reader-guide.md)保留微信已返回的 HTML、样式和 SVG。用保存的 `source.html` 做回读，已由平台删除的内容需用同版提交前源码核对。`preview.html` 只用于本地看效果，不能作为微信保存后的原始证据或待粘贴稿。

文件对照以同类标签、动画目标类型和顺序为基础，忽略常见的图片包装、结尾空行和转存尺寸。重排、不同版本或不同编辑器的输出会降低定位精度。新增证据先用同一稿校准，明确保留、丢失与尚未知晓的边界。不要仅凭一次现象将整个属性列为禁用。
