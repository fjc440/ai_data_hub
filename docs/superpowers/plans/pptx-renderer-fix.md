# PPTX 渲染器修复记录

## 修改文件

- `src/lib/utils/pptxToHtml.ts` — 唯一修改的源文件（前端 PPTX→Canvas 渲染器）

## 问题描述

Open WebUI 的 PPTX 文件预览功能存在多个渲染问题：文字不显示、图片覆盖文字、表格丢失、网格线缺失、布局模板内容缺失、组合形状位置错乱等。

---

## 修复清单

### 1. 图层顺序错误（z-order）

**原因：** 代码将所有 `p:sp`（文字）放在数组前面先绘制，再绘制所有 `p:pic`（图片）。全屏背景图被最后绘制，覆盖了所有文字。

**修复：** 按 XML 文档原始顺序遍历子元素，保持正确图层叠加。

```js
// 修复前
const shapes = [
    ...Array.from(spTree.getElementsByTagName('p:sp')),
    ...Array.from(spTree.getElementsByTagName('p:pic'))
];

// 修复后 - 按文档顺序收集，包含所有类型
const collectShapes = (parent: Element) => {
    for (const el of Array.from(parent.children)) {
        const tag = el.tagName;
        if (tag === 'p:sp' || tag === 'p:pic' || tag === 'p:graphicFrame' || tag === 'p:cxnSp' || tag === 'p:grpSp') {
            shapes.push(el);
        }
    }
};
```

### 2. graphicFrame（表格）支持

**原因：** 原代码不处理 `p:graphicFrame`，PPTX 中的表格内容（`a:tbl`）完全丢失。

**修复：** 新增表格渲染逻辑——遍历 `a:tr`（行）和 `a:tc`（单元格），按单元格位置绘制文字。

### 3. 文字被 clip 裁剪

**原因：** 对每个文字 shape 做严格矩形裁剪 `ctx.clip()`，并在超出 shape 高度时 break。PowerPoint 允许文字溢出边界。

**修复：**
- 去掉 `ctx.clip()` 裁剪
- break 条件从 `cursorY > y + h` 改为 `cursorY > slideH`

### 4. 形状填充色误判

**原因：** `getElementsByTagName('a:solidFill')` 递归查找，把 `a:ln`（边框）内部的 solidFill 误当成形状本体的填充。导致无填充的形状被错误填色。

**修复：** 只查找 `spPr` 直接子元素的 `a:solidFill`：

```js
let shapeFill: Element | null = null;
for (const child of Array.from(spPr.children)) {
    if (child.tagName === 'a:solidFill') {
        shapeFill = child;
        break;
    }
}
```

### 5. 形状边框和线条渲染

**原因：** 原代码只画文字和图片，不画形状的边框（`a:ln`）和填充。网格线、表格边框、分类标签背景等全部缺失。

**修复：** 新增形状渲染：
- 矩形填充：`ctx.fillRect()` 绘制带背景色的矩形
- 矩形边框：`ctx.strokeRect()` 绘制描边
- 线条形状：`prstGeom="line"` 时用 `ctx.moveTo/lineTo/stroke` 绘制直线

### 6. cxnSp（连接线）支持

**原因：** 原代码不处理 `p:cxnSp` 元素。幻灯片布局中的网格线全部使用连接线。

**修复：** 将 `p:cxnSp` 加入 shape 收集列表，它的 `p:spPr` 结构与普通 shape 相同，由边框渲染逻辑统一处理。

### 7. schemeClr（主题色）支持

**原因：** 原代码只识别 `a:srgbClr`（直接 RGB 值），不支持 `a:schemeClr`（主题色引用）。布局中的网格线使用主题色。

**修复：** 新增 `resolveColor()` 函数和主题色映射表：

```js
const SCHEME_COLORS: Record<string, string> = {
    bg1: '#FFFFFF', lt1: '#FFFFFF', bg2: '#E7E6E6', lt2: '#E7E6E6',
    tx1: '#000000', dk1: '#000000', tx2: '#44546A', dk2: '#44546A',
    accent1: '#4472C4', accent2: '#ED7D31', accent3: '#A5A5A5',
    accent4: '#FFC000', accent5: '#5B9BD5', accent6: '#70AD47'
};

const resolveColor = (fillEl: Element): string | null => {
    const srgb = fillEl.getElementsByTagName('a:srgbClr')[0];
    if (srgb) return `#${srgb.getAttribute('val')}`;
    const scheme = fillEl.getElementsByTagName('a:schemeClr')[0];
    if (scheme) return SCHEME_COLORS[scheme.getAttribute('val') ?? ''] ?? '#000000';
    return null;
};
```

### 8. Slide Layout（布局模板）渲染

**原因：** 原代码只渲染 slide 本身的 shape，不渲染 slide layout 中的内容。时间线表头（季度、月份）、网格线等全在 layout 中。

**修复：**
1. 从 slide 的 `.rels` 文件中找到对应的 layout 路径
2. 加载 layout XML，收集非占位符的形状
3. 在 slide 内容之前渲染 layout 形状（作为模板背景）

### 9. Placeholder（占位符）位置继承

**原因：** 占位符 shape（如标题）在 slide XML 中没有 `xfrm`（位置信息），位置从 slide layout 继承。代码找不到 xfrm 就跳过。

**修复：**
1. 加载 layout 时，建立 placeholder type/idx → 位置的映射
2. 当 shape 无 xfrm 时，查找其 `<p:ph>` 标记，用 layout 中对应位置渲染

```js
const ph = shape.getElementsByTagName('p:ph')[0];
const phType = ph.getAttribute('type') ?? '';
const key = phType ? `type:${phType}` : `idx:${phIdx}`;
const pos = phPositions[key];
```

### 10. Group Shape（组合形状）坐标变换

**原因：** 组内子元素的 xfrm 位置是组的内部坐标系，不是幻灯片绝对坐标。直接使用导致图片位置错乱。

**修复：** 渲染组合形状时，应用坐标变换：

```js
// 组变换参数
// gx, gy = 组在幻灯片的位置
// gw, gh = 组在幻灯片的大小
// cox, coy = 子坐标空间原点
// cow, coh = 子坐标空间大小

// 子元素绝对位置 = 组位置 + (子位置 - 子原点) * 组大小 / 子空间大小
const absX = emuToPx(gx + (sx - cox) * gw / cow);
const absY = emuToPx(gy + (sy - coy) * gh / coh);
const absW = emuToPx(sw * gw / cow);
const absH = emuToPx(sh * gh / coh);
```

---

## 修改摘要表

| # | 修改点 | 原始行为 | 修复后行为 |
|---|--------|----------|------------|
| 1 | Shape 遍历顺序 | 先所有 sp，再所有 pic | 按文档顺序遍历 |
| 2 | graphicFrame | 跳过 | 渲染表格文字 |
| 3 | 文字裁剪 | 严格按 shape 边界 clip | 不裁剪，允许溢出 |
| 4 | 填充色查找 | 递归查找（误判） | 仅查找 spPr 直接子元素 |
| 5 | 形状边框/填充 | 不渲染 | 渲染填充和描边 |
| 6 | cxnSp 连接线 | 不支持 | 支持渲染 |
| 7 | schemeClr 主题色 | 不支持 | 映射为近似 RGB |
| 8 | Slide Layout | 不渲染 | 渲染 layout 非占位符内容 |
| 9 | Placeholder 位置 | 无 xfrm 跳过 | 从 layout 继承位置 |
| 10 | Group 坐标 | 直接用内部坐标（错误） | 应用组变换到绝对坐标 |

---

## 已知限制

以下特性仍不支持，如需高保真渲染建议切换到 LibreOffice headless 方案：

- 主题渐变填充（gradFill）
- 母版（slideMaster）内容继承
- 图表（chart）、SmartArt
- 动画、过渡效果
- think-cell 等插件生成的动态内容
- 精确的主题色（当前为近似默认值）
- 文字对齐（居中、右对齐等）
- 文字行距/段距的精确控制
- 圆角矩形、椭圆等非矩形几何

## 构建方式

```bash
cd open-webui
npx vite build
```

项目使用预编译的 `build/` 目录提供静态文件（非 dev server），代码修改后必须手动重新构建才能生效。
