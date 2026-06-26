/**
 * Lightweight PPTX → Image renderer.
 *
 * Extracts text and images from each slide and renders them
 * directly to canvas, returning PNG data URLs.
 *
 * Uses jszip (dynamically imported) and the browser Canvas 2D API.
 * No theme resolution, charts, SmartArt, or animations — preview only.
 */

const EMU_PER_PX = 9525;
const emuToPx = (emu: number) => Math.round(emu / EMU_PER_PX);

/** Supersampling factor: canvas is rendered this many times larger than the
 *  logical slide size, then displayed at logical size for a sharp result. */
const RENDER_SCALE = 2;

/** Convert point sizes (PPTX spcPts is in hundredths of a point) to pixels. */
const ptToPx = (pt: number) => (pt * 96) / 72;

const parseEmu = (val: string | null | undefined): number => (val ? parseInt(val, 10) || 0 : 0);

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

const drawPresetPath = (
	ctx: CanvasRenderingContext2D,
	geom: string,
	x: number,
	y: number,
	w: number,
	h: number
) => {
	if (geom === 'ellipse') {
		ctx.beginPath();
		ctx.ellipse(x + w / 2, y + h / 2, Math.max(1, w / 2), Math.max(1, h / 2), 0, 0, Math.PI * 2);
		return true;
	}
	if (geom === 'rect') {
		ctx.beginPath();
		ctx.rect(x, y, w || 1, h || 1);
		return true;
	}
	return false;
};

/** Load a data URI into an Image element and wait for it. */
const loadImage = (src: string): Promise<HTMLImageElement> =>
	new Promise((resolve, reject) => {
		const img = new Image();
		img.onload = () => resolve(img);
		img.onerror = () => reject(new Error('Failed to load image'));
		img.src = src;
	});

/**
 * Convert PPTX ArrayBuffer → array of PNG data URL strings, one per slide.
 */
export async function pptxToImages(
	buffer: ArrayBuffer
): Promise<{ images: string[]; width: number; height: number }> {
	const JSZip = (await import('jszip')).default;
	const zip = await JSZip.loadAsync(buffer);

	// ── Read slide dimensions from presentation.xml ──────────────────
	let slideW = 960;
	let slideH = 540;
	const presXml = zip.file('ppt/presentation.xml');
	if (presXml) {
		const presText = await presXml.async('text');
		const presDoc = new DOMParser().parseFromString(presText, 'application/xml');
		const sldSz = presDoc.getElementsByTagName('p:sldSz')[0];
		if (sldSz) {
			slideW = emuToPx(parseEmu(sldSz.getAttribute('cx')));
			slideH = emuToPx(parseEmu(sldSz.getAttribute('cy')));
		}
	}

	// ── Collect media files (images) as base64 data URIs ─────────────
	const media: Record<string, string> = {};
	const mediaFiles = Object.keys(zip.files).filter((f) => f.startsWith('ppt/media/'));
	await Promise.all(
		mediaFiles.map(async (path) => {
			const file = zip.file(path);
			if (!file) return;
			const base64 = await file.async('base64');
			const ext = path.split('.').pop()?.toLowerCase() ?? '';
			const mime =
				ext === 'png'
					? 'image/png'
					: ext === 'gif'
						? 'image/gif'
						: ext === 'svg'
							? 'image/svg+xml'
							: ext === 'emf' || ext === 'wmf'
								? 'image/x-emf'
								: 'image/jpeg';
			media[path] = `data:${mime};base64,${base64}`;
		})
	);

	// ── Discover slide files ─────────────────────────────────────────
	const slideFiles = Object.keys(zip.files)
		.filter((f) => /^ppt\/slides\/slide\d+\.xml$/.test(f))
		.sort((a, b) => {
			const na = parseInt(a.match(/slide(\d+)/)?.[1] ?? '0');
			const nb = parseInt(b.match(/slide(\d+)/)?.[1] ?? '0');
			return na - nb;
		});

	const images: string[] = [];

	for (const slidePath of slideFiles) {
		const slideText = await zip.file(slidePath)!.async('text');
		const slideDoc = new DOMParser().parseFromString(slideText, 'application/xml');

		// Load relationship file for this slide to resolve image references
		const slideNum = slidePath.match(/slide(\d+)/)?.[1];
		const relsPath = `ppt/slides/_rels/slide${slideNum}.xml.rels`;
		const rels: Record<string, string> = {};
		let layoutPath = '';
		const relsFile = zip.file(relsPath);
		if (relsFile) {
			const relsText = await relsFile.async('text');
			const relsDoc = new DOMParser().parseFromString(relsText, 'application/xml');
			const relEls = relsDoc.getElementsByTagName('Relationship');
			for (let i = 0; i < relEls.length; i++) {
				const rel = relEls[i];
				const id = rel.getAttribute('Id') ?? '';
				const target = rel.getAttribute('Target') ?? '';
				if (target.startsWith('../')) {
					rels[id] = 'ppt/' + target.replace('../', '');
				} else {
					rels[id] = target;
				}
				if (target.includes('slideLayout')) {
					layoutPath = target.startsWith('../') ? 'ppt/' + target.replace('../', '') : target;
				}
			}
		}

		// Load placeholder positions from slide layout
		const phPositions: Record<string, { x: number; y: number; w: number; h: number }> = {};
		if (layoutPath) {
			const layoutFile = zip.file(layoutPath);
			if (layoutFile) {
				const layoutText = await layoutFile.async('text');
				const layoutDoc = new DOMParser().parseFromString(layoutText, 'application/xml');
				const layoutSps = layoutDoc.getElementsByTagName('p:sp');
				for (let i = 0; i < layoutSps.length; i++) {
					const lsp = layoutSps[i];
					const ph = lsp.getElementsByTagName('p:ph')[0];
					if (!ph) continue;
					const phType = ph.getAttribute('type') ?? '';
					const phIdx = ph.getAttribute('idx') ?? '';
					const xfrm = lsp.getElementsByTagName('a:xfrm')[0];
					if (!xfrm) continue;
					const off = xfrm.getElementsByTagName('a:off')[0];
					const ext = xfrm.getElementsByTagName('a:ext')[0];
					if (!off || !ext) continue;
					const key = phType ? `type:${phType}` : `idx:${phIdx}`;
					phPositions[key] = {
						x: emuToPx(parseEmu(off.getAttribute('x'))),
						y: emuToPx(parseEmu(off.getAttribute('y'))),
						w: emuToPx(parseEmu(ext.getAttribute('cx'))),
						h: emuToPx(parseEmu(ext.getAttribute('cy')))
					};
				}
			}
		}

		// ── Create canvas and render slide ───────────────────────────
		// Render at a higher pixel density so the exported PNG stays crisp
		// when scaled up in the preview (source canvas was 1× → browser
		// upscaling blurred everything, especially text and small icons).
		const canvas = document.createElement('canvas');
		canvas.width = slideW * RENDER_SCALE;
		canvas.height = slideH * RENDER_SCALE;
		const ctx = canvas.getContext('2d')!;
		ctx.scale(RENDER_SCALE, RENDER_SCALE);
		ctx.imageSmoothingEnabled = true;
		ctx.imageSmoothingQuality = 'high';

		// White background
		ctx.fillStyle = '#ffffff';
		ctx.fillRect(0, 0, slideW, slideH);

		const spTree = slideDoc.getElementsByTagName('p:spTree')[0];
		if (!spTree) {
			images.push(canvas.toDataURL('image/png'));
			continue;
		}

		const shapes: Element[] = [];
		const collectShapes = (parent: Element) => {
			for (const el of Array.from(parent.children)) {
				const tag = el.tagName;
				if (tag === 'p:sp' || tag === 'p:pic' || tag === 'p:graphicFrame' || tag === 'p:cxnSp' || tag === 'p:grpSp') {
					shapes.push(el);
				}
			}
		};

		// Render layout shapes first (excluding placeholders)
		if (layoutPath) {
			const layoutFile = zip.file(layoutPath);
			if (layoutFile) {
				const layoutText = await layoutFile.async('text');
				const layoutDoc = new DOMParser().parseFromString(layoutText, 'application/xml');
				const layoutSpTree = layoutDoc.getElementsByTagName('p:spTree')[0];
				if (layoutSpTree) {
					const layoutShapes: Element[] = [];
					for (const el of Array.from(layoutSpTree.children)) {
						const tag = el.tagName;
						if (tag === 'p:sp' || tag === 'p:pic' || tag === 'p:graphicFrame' || tag === 'p:cxnSp') {
							// Skip placeholders (they just define positions, not content)
							const ph = el.getElementsByTagName('p:ph')[0];
							if (ph) continue;
							layoutShapes.push(el);
						} else if (tag === 'p:grpSp') {
							// Simple: collect direct children of groups
							for (const sub of Array.from(el.children)) {
								const stag = sub.tagName;
								if (stag === 'p:sp' || stag === 'p:pic' || stag === 'p:cxnSp' || stag === 'p:graphicFrame') {
									const ph = sub.getElementsByTagName('p:ph')[0];
									if (ph) continue;
									layoutShapes.push(sub);
								}
							}
						}
					}
					// Add layout shapes before slide shapes
					shapes.push(...layoutShapes);
				}
			}
		}

		collectShapes(spTree);

		for (const shape of shapes) {
			let x: number, y: number, w: number, h: number;

			const xfrm =
				shape.getElementsByTagName('a:xfrm')[0] ?? shape.getElementsByTagName('p:xfrm')[0];
			if (xfrm) {
				const off = xfrm.getElementsByTagName('a:off')[0];
				const ext = xfrm.getElementsByTagName('a:ext')[0];
				if (!off || !ext) continue;
				x = emuToPx(parseEmu(off.getAttribute('x')));
				y = emuToPx(parseEmu(off.getAttribute('y')));
				w = emuToPx(parseEmu(ext.getAttribute('cx')));
				h = emuToPx(parseEmu(ext.getAttribute('cy')));
			} else {
				// Try placeholder position from layout
				const ph = shape.getElementsByTagName('p:ph')[0];
				if (!ph) continue;
				const phType = ph.getAttribute('type') ?? '';
				const phIdx = ph.getAttribute('idx') ?? '';
				const key = phType ? `type:${phType}` : `idx:${phIdx}`;
				const pos = phPositions[key];
				if (!pos) continue;
				x = pos.x;
				y = pos.y;
				w = pos.w;
				h = pos.h;
			}

			if (w === 0 && h === 0) continue;

			// ── Group shape ──────────────────────────────────────────
			if (shape.tagName === 'p:grpSp') {
				const grpSpPr = shape.getElementsByTagName('p:grpSpPr')[0];
				if (!grpSpPr) continue;
				const grpXfrm = grpSpPr.getElementsByTagName('a:xfrm')[0];
				if (!grpXfrm) continue;
				const grpOff = grpXfrm.getElementsByTagName('a:off')[0];
				const grpExt = grpXfrm.getElementsByTagName('a:ext')[0];
				const chOff = grpXfrm.getElementsByTagName('a:chOff')[0];
				const chExt = grpXfrm.getElementsByTagName('a:chExt')[0];
				if (!grpOff || !grpExt || !chOff || !chExt) continue;

				const gx = parseEmu(grpOff.getAttribute('x'));
				const gy = parseEmu(grpOff.getAttribute('y'));
				const gw = parseEmu(grpExt.getAttribute('cx'));
				const gh = parseEmu(grpExt.getAttribute('cy'));
				const cox = parseEmu(chOff.getAttribute('x'));
				const coy = parseEmu(chOff.getAttribute('y'));
				const cow = parseEmu(chExt.getAttribute('cx')) || 1;
				const coh = parseEmu(chExt.getAttribute('cy')) || 1;

				for (const sub of Array.from(shape.children)) {
					const stag = sub.tagName;
					if (stag !== 'p:sp' && stag !== 'p:pic' && stag !== 'p:cxnSp') continue;
					const subXfrm = sub.getElementsByTagName('a:xfrm')[0];
					if (!subXfrm) continue;
					const subOff = subXfrm.getElementsByTagName('a:off')[0];
					const subExt = subXfrm.getElementsByTagName('a:ext')[0];
					if (!subOff || !subExt) continue;

					const sx = parseEmu(subOff.getAttribute('x'));
					const sy = parseEmu(subOff.getAttribute('y'));
					const sw = parseEmu(subExt.getAttribute('cx'));
					const sh = parseEmu(subExt.getAttribute('cy'));

					const absX = emuToPx(gx + (sx - cox) * gw / cow);
					const absY = emuToPx(gy + (sy - coy) * gh / coh);
					const absW = emuToPx(sw * gw / cow);
					const absH = emuToPx(sh * gh / coh);

					// Render pic in group
					const blip = sub.getElementsByTagName('a:blip')[0];
					if (blip) {
						const rEmbed = blip.getAttribute('r:embed') ?? '';
						const mediaPath = rels[rEmbed];
						const dataUri = mediaPath ? media[mediaPath] : '';
						if (dataUri && !dataUri.includes('image/x-emf')) {
							try {
								const img = await loadImage(dataUri);
								ctx.drawImage(img, absX, absY, absW, absH);
							} catch { /* skip */ }
						}
					}
				}
				continue;
			}

			// ── Shape fill and outline ───────────────────────────────
			const spPr = shape.getElementsByTagName('p:spPr')[0];
			if (spPr) {
				const prstGeom = spPr.getElementsByTagName('a:prstGeom')[0];
				const geom = prstGeom?.getAttribute('prst') ?? 'rect';

				// Only look for solidFill as direct child of spPr (not inside a:ln)
				let shapeFill: Element | null = null;
				for (const child of Array.from(spPr.children)) {
					if (child.tagName === 'a:solidFill') {
						shapeFill = child;
						break;
					}
				}
				if (shapeFill) {
					const srgb = shapeFill.getElementsByTagName('a:srgbClr')[0];
					if (srgb) {
						ctx.fillStyle = `#${srgb.getAttribute('val')}`;
						if (drawPresetPath(ctx, geom, x, y, w, h)) {
							ctx.fill();
						} else {
							ctx.fillRect(x, y, w || 1, h || 1);
						}
					}
				}

				const ln = spPr.getElementsByTagName('a:ln')[0];
				if (ln && !ln.getElementsByTagName('a:noFill')[0]) {
					const lnFill = ln.getElementsByTagName('a:solidFill')[0];
					if (lnFill) {
						const lnColor = resolveColor(lnFill);
						if (lnColor) {
							const lnW = Math.max(1, emuToPx(parseEmu(ln.getAttribute('w'))));
							ctx.strokeStyle = lnColor;
							ctx.lineWidth = lnW;
							if (geom === 'line') {
								ctx.beginPath();
								ctx.moveTo(x, y);
								ctx.lineTo(x + w, y + h);
								ctx.stroke();
							} else if (drawPresetPath(ctx, geom, x, y, w, h)) {
								ctx.stroke();
							} else {
								ctx.strokeRect(x, y, w || 1, h || 1);
							}
						}
					}
				}
			}

			// ── Picture ──────────────────────────────────────────────
			const blipFill = shape.getElementsByTagName('p:blipFill')[0];
			if (blipFill) {
				const blip = blipFill.getElementsByTagName('a:blip')[0];
				if (blip) {
					const rEmbed = blip.getAttribute('r:embed') ?? '';
					const mediaPath = rels[rEmbed];
					const dataUri = mediaPath ? media[mediaPath] : '';
					if (dataUri && !dataUri.includes('image/x-emf')) {
						try {
							const img = await loadImage(dataUri);
							ctx.drawImage(img, x, y, w, h);
						} catch {
							// Skip images that fail to load
						}
					}
				}
				continue;
			}

			// ── Table (graphicFrame) ─────────────────────────────────
			const tbl = shape.getElementsByTagName('a:tbl')[0];
			if (tbl) {
				ctx.save();
				ctx.beginPath();
				ctx.rect(x, y, w, h);
				ctx.clip();

				const rows = Array.from(tbl.children).filter((e) => e.tagName === 'a:tr');
				const rowCount = rows.length;
				const rowHeight = rowCount > 0 ? h / rowCount : h;
				let cellY = y;

				for (const row of rows) {
					const cells = Array.from(row.children).filter((e) => e.tagName === 'a:tc');
					const cellCount = cells.length;
					const cellWidth = cellCount > 0 ? w / cellCount : w;
					let cellX = x;

					for (const cell of cells) {
						const txBodyCell = cell.getElementsByTagName('a:txBody')[0];
						if (txBodyCell) {
							const paragraphs = txBodyCell.getElementsByTagName('a:p');
							let curY = cellY + 12;

							for (let pi = 0; pi < paragraphs.length; pi++) {
								const para = paragraphs[pi];
								const runs = para.getElementsByTagName('a:r');
								if (runs.length === 0) {
									curY += 14;
									continue;
								}

								let maxFontPt = 10;
								for (let ri = 0; ri < runs.length; ri++) {
									const rPr = runs[ri].getElementsByTagName('a:rPr')[0];
									if (rPr) {
										const sz = rPr.getAttribute('sz');
										if (sz) {
											const pt = parseInt(sz, 10) / 100;
											if (pt > maxFontPt) maxFontPt = pt;
										}
									}
								}

								const lineH = maxFontPt * 1.4;
								curY += maxFontPt;
								let curX = cellX + 4;

								for (let ri = 0; ri < runs.length; ri++) {
									const run = runs[ri];
									const rPr = run.getElementsByTagName('a:rPr')[0];
									const text = run.getElementsByTagName('a:t')[0]?.textContent ?? '';
									if (!text) continue;

									let fontPt = 10;
									let bold = false;
									let italic = false;
									let color = '#000000';

									if (rPr) {
										if (rPr.getAttribute('b') === '1') bold = true;
										if (rPr.getAttribute('i') === '1') italic = true;
										const sz = rPr.getAttribute('sz');
										if (sz) fontPt = parseInt(sz, 10) / 100;
										const solidFill = rPr.getElementsByTagName('a:solidFill')[0];
										if (solidFill) {
											const srgb = solidFill.getElementsByTagName('a:srgbClr')[0];
											if (srgb) {
												const val = srgb.getAttribute('val');
												if (val) color = `#${val}`;
											}
										}
									}

									ctx.font = `${italic ? 'italic ' : ''}${bold ? 'bold ' : ''}${fontPt}pt Calibri, Arial, sans-serif`;
									ctx.fillStyle = color;
									ctx.textBaseline = 'alphabetic';

									const words = text.split(/(\s+)/);
									for (const word of words) {
										const metrics = ctx.measureText(word);
										if (curX + metrics.width > cellX + cellWidth && curX > cellX + 4) {
											curX = cellX + 4;
											curY += lineH;
										}
										if (curY > cellY + rowHeight) break;
										ctx.fillText(word, curX, curY);
										curX += metrics.width;
									}
								}
								curY += lineH * 0.3;
							}
						}
						cellX += cellWidth;
					}
					cellY += rowHeight;
				}

				ctx.restore();
				continue;
			}

			// ── Text shape ───────────────────────────────────────────
			const txBody = shape.getElementsByTagName('p:txBody')[0];
			if (!txBody) continue;

			const defaultFontSize = 12;

			// Body insets (default 0.1"/0.05" per OOXML spec) and vertical anchor.
			const bodyPr = txBody.getElementsByTagName('a:bodyPr')[0];
			const readIns = (attr: string, def: number) => {
				const raw = bodyPr?.getAttribute(attr);
				return raw != null ? emuToPx(parseEmu(raw)) : def;
			};
			const lIns = readIns('lIns', 10);
			const rIns = readIns('rIns', 10);
			const tIns = readIns('tIns', 5);
			const bIns = readIns('bIns', 5);
			const anchor = bodyPr?.getAttribute('anchor') ?? 't';
			const innerW = Math.max(1, w - lIns - rIns);

			// First pass: wrap every paragraph into laid-out lines so we can
			// honor horizontal alignment and vertical anchoring before drawing.
			type Seg = { text: string; font: string; color: string; width: number };
			type Line = {
				segs: Seg[];
				pt: number;
				width: number;
				align: string;
				padTop: number;
				padBottom: number;
			};
			const lines: Line[] = [];

			// spcBef/spcAft come as spcPts (hundredths of a point) → px.
			const readSpacing = (pPr: Element | undefined, tag: string): number => {
				const el = pPr?.getElementsByTagName(tag)[0];
				const pts = el?.getElementsByTagName('a:spcPts')[0];
				if (pts) return ptToPx(parseInt(pts.getAttribute('val') ?? '0', 10) / 100);
				return 0;
			};

			const paragraphs = txBody.getElementsByTagName('a:p');
			for (let pi = 0; pi < paragraphs.length; pi++) {
				const para = paragraphs[pi];
				const pPr = para.getElementsByTagName('a:pPr')[0];
				const align = pPr?.getAttribute('algn') ?? 'l';
				const spcBef = readSpacing(pPr, 'a:spcBef');
				const spcAft = readSpacing(pPr, 'a:spcAft');
				const runs = para.getElementsByTagName('a:r');

				if (runs.length === 0) {
					lines.push({
						segs: [],
						pt: defaultFontSize,
						width: 0,
						align,
						padTop: spcBef,
						padBottom: spcAft
					});
					continue;
				}

				// Tokenize all runs into styled words (keeping whitespace tokens).
				type Token = { text: string; font: string; color: string; pt: number; width: number };
				const tokens: Token[] = [];
				for (let ri = 0; ri < runs.length; ri++) {
					const rPr = runs[ri].getElementsByTagName('a:rPr')[0];
					const text = runs[ri].getElementsByTagName('a:t')[0]?.textContent ?? '';
					if (!text) continue;

					let fontPt = defaultFontSize;
					let bold = false;
					let italic = false;
					let color = '#000000';
					let family = 'Calibri';
					if (rPr) {
						if (rPr.getAttribute('b') === '1') bold = true;
						if (rPr.getAttribute('i') === '1') italic = true;
						const sz = rPr.getAttribute('sz');
						if (sz) fontPt = parseInt(sz, 10) / 100;
						const solidFill = rPr.getElementsByTagName('a:solidFill')[0];
						const srgb = solidFill?.getElementsByTagName('a:srgbClr')[0];
						const val = srgb?.getAttribute('val');
						if (val) color = `#${val}`;
						const tf = rPr.getElementsByTagName('a:latin')[0]?.getAttribute('typeface');
						if (tf) family = tf;
					}

					const font = `${italic ? 'italic ' : ''}${bold ? 'bold ' : ''}${fontPt}pt "${family}", Calibri, Arial, sans-serif`;
					ctx.font = font;
					for (const part of text.split(/(\s+)/)) {
						if (part === '') continue;
						tokens.push({ text: part, font, color, pt: fontPt, width: ctx.measureText(part).width });
					}
				}

				// Greedy word-wrap into lines within innerW.
				let cur: Seg[] = [];
				let curWidth = 0;
				let curPt = 0;
				let firstLine = true;
				const flush = (isLast: boolean) => {
					lines.push({
						segs: cur,
						pt: curPt || defaultFontSize,
						width: curWidth,
						align,
						padTop: firstLine ? spcBef : 0,
						padBottom: isLast ? spcAft : 0
					});
					firstLine = false;
				};
				for (const tok of tokens) {
					const isSpace = /^\s+$/.test(tok.text);
					if (isSpace && cur.length === 0) continue; // drop leading space
					if (!isSpace && cur.length > 0 && curWidth + tok.width > innerW) {
						flush(false);
						cur = [];
						curWidth = 0;
						curPt = 0;
					}
					cur.push({ text: tok.text, font: tok.font, color: tok.color, width: tok.width });
					curWidth += tok.width;
					if (tok.pt > curPt) curPt = tok.pt;
				}
				flush(true);
			}

			// Second pass: position vertically per anchor, then draw each line.
			const lineGap = 1.6; // single line spacing ≈ 1.2× font size
			let totalHeight = 0;
			for (const ln of lines) totalHeight += ln.padTop + ln.pt * lineGap + ln.padBottom;

			let curY: number;
			if (anchor === 'ctr') curY = y + Math.max(tIns, (h - totalHeight) / 2);
			else if (anchor === 'b') curY = y + Math.max(tIns, h - bIns - totalHeight);
			else curY = y + tIns;

			ctx.save();
			ctx.textBaseline = 'alphabetic';
			for (const ln of lines) {
				curY += ln.padTop;
				const baseline = curY + ln.pt; // ascent ≈ font size from line top
				let drawX: number;
				if (ln.align === 'ctr') drawX = x + lIns + (innerW - ln.width) / 2;
				else if (ln.align === 'r') drawX = x + w - rIns - ln.width;
				else drawX = x + lIns;

				if (baseline <= slideH) {
					for (const seg of ln.segs) {
						ctx.font = seg.font;
						ctx.fillStyle = seg.color;
						ctx.fillText(seg.text, drawX, baseline);
						drawX += seg.width;
					}
				}
				curY += ln.pt * lineGap + ln.padBottom;
			}
			ctx.restore();
		}

		images.push(canvas.toDataURL('image/png'));
	}

	return { images, width: slideW, height: slideH };
}
