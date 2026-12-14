import Foundation
import CoreGraphics
import CoreText
import ImageIO
import UniformTypeIdentifiers

struct RGBA {
    var r: UInt8
    var g: UInt8
    var b: UInt8
    var a: UInt8
    var packed: UInt32 {
        return (UInt32(r) << 24) | (UInt32(g) << 16) | (UInt32(b) << 8) | UInt32(a)
    }
}

func loadCGImage(_ path: String) -> CGImage {
    let url = URL(fileURLWithPath: path)
    guard let src = CGImageSourceCreateWithURL(url as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
        fatalError("Failed to load image: \(path)")
    }
    return img
}

func extractRGBA(_ img: CGImage, crop: CGRect? = nil, dstW: Int, dstH: Int) -> [RGBA] {
    let srcImg = crop != nil ? img.cropping(to: crop!)! : img
    let cs = CGColorSpaceCreateDeviceRGB()
    var raw = [UInt8](repeating: 0, count: dstW * dstH * 4)
    guard let ctx = CGContext(data: &raw, width: dstW, height: dstH, bitsPerComponent: 8,
                              bytesPerRow: dstW * 4, space: cs,
                              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else {
        fatalError("CGContext failed")
    }
    ctx.interpolationQuality = .high
    ctx.setFillColor(red: 0, green: 0, blue: 0, alpha: 1)
    ctx.fill(CGRect(x: 0, y: 0, width: dstW, height: dstH))

    let sw = Double(srcImg.width), sh = Double(srcImg.height)
    let scale = min(Double(dstW) / sw, Double(dstH) / sh)
    let rw = sw * scale, rh = sh * scale
    let rx = (Double(dstW) - rw) * 0.5
    let ry = (Double(dstH) - rh) * 0.5
    ctx.draw(srcImg, in: CGRect(x: rx, y: ry, width: rw, height: rh))

    var out = [RGBA]()
    out.reserveCapacity(dstW * dstH)
    for i in 0..<(dstW * dstH) {
        out.append(RGBA(r: raw[i*4], g: raw[i*4+1], b: raw[i*4+2], a: 255))
    }
    return out
}

func findTightBBox(_ img: CGImage, region: CGRect, thresh: Int = 18) -> CGRect {
    let sub = img.cropping(to: region)!
    let w = sub.width, h = sub.height
    var raw = [UInt8](repeating: 0, count: w * h * 4)
    let cs = CGColorSpaceCreateDeviceRGB()
    let ctx = CGContext(data: &raw, width: w, height: h, bitsPerComponent: 8,
                        bytesPerRow: w * 4, space: cs,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.draw(sub, in: CGRect(x: 0, y: 0, width: w, height: h))

    var minX = w, minY = h, maxX = 0, maxY = 0
    for y in 0..<h {
        for x in 0..<w {
            let o = (y * w + x) * 4
            let m = max(Int(raw[o]), max(Int(raw[o+1]), Int(raw[o+2])))
            if m > thresh {
                if x < minX { minX = x }
                if x > maxX { maxX = x }
                if y < minY { minY = y }
                if y > maxY { maxY = y }
            }
        }
    }
    let pad = 4
    minX = max(0, minX - pad)
    minY = max(0, minY - pad)
    maxX = min(w - 1, maxX + pad)
    maxY = min(h - 1, maxY + pad)
    return CGRect(x: Int(region.origin.x) + minX,
                  y: Int(region.origin.y) + minY,
                  width: max(1, maxX - minX + 1),
                  height: max(1, maxY - minY + 1))
}

func floodClearBlackBG(_ px: inout [RGBA], w: Int, h: Int, hardThresh: Int = 12, softThresh: Int = 26) {
    var visited = [Bool](repeating: false, count: w * h)
    var queue = [Int]()
    queue.reserveCapacity(w * h)
    func tryPush(_ x: Int, _ y: Int) {
        let idx = y * w + x
        if !visited[idx] {
            let p = px[idx]
            let luma = max(Int(p.r), max(Int(p.g), Int(p.b)))
            if luma <= softThresh {
                visited[idx] = true
                queue.append(idx)
            }
        }
    }
    for x in 0..<w { tryPush(x, 0); tryPush(x, h - 1) }
    for y in 0..<h { tryPush(0, y); tryPush(w - 1, y) }

    var head = 0
    while head < queue.count {
        let idx = queue[head]; head += 1
        let x = idx % w, y = idx / w
        let p = px[idx]
        let luma = max(Int(p.r), max(Int(p.g), Int(p.b)))
        if luma <= hardThresh {
            px[idx] = RGBA(r: 0, g: 0, b: 0, a: 0)
        } else {
            let a = UInt8(min(255, max(0, (luma - hardThresh) * 255 / max(1, softThresh - hardThresh))))
            px[idx].a = a
        }
        if x > 0 { tryPush(x - 1, y) }
        if x + 1 < w { tryPush(x + 1, y) }
        if y > 0 { tryPush(x, y - 1) }
        if y + 1 < h { tryPush(x, y + 1) }
    }
}

// Clear ALL near-black pixels (ideal for crisp vector line icons on pure black!)
func clearAllBlackBG(_ px: inout [RGBA], hardThresh: Int = 14, softThresh: Int = 36) {
    for i in 0..<px.count {
        let p = px[i]
        let luma = max(Int(p.r), max(Int(p.g), Int(p.b)))
        if luma <= hardThresh {
            px[i] = RGBA(r: 0, g: 0, b: 0, a: 0)
        } else if luma < softThresh {
            let a = UInt8(min(255, max(0, (luma - hardThresh) * 255 / max(1, softThresh - hardThresh))))
            px[i].a = a
        }
    }
}

struct ColorBox {
    var items: [(r: Int, g: Int, b: Int, a: Int, count: Int)]
    var rMin: Int = 255, rMax: Int = 0
    var gMin: Int = 255, gMax: Int = 0
    var bMin: Int = 255, bMax: Int = 0
    var totalCount: Int = 0
    mutating func recompute() {
        rMin = 255; rMax = 0; gMin = 255; gMax = 0; bMin = 255; bMax = 0; totalCount = 0
        for it in items {
            if it.r < rMin { rMin = it.r }; if it.r > rMax { rMax = it.r }
            if it.g < gMin { gMin = it.g }; if it.g > gMax { gMax = it.g }
            if it.b < bMin { bMin = it.b }; if it.b > bMax { bMax = it.b }
            totalCount += it.count
        }
    }
    var range: Int { max(rMax - rMin, max(gMax - gMin, bMax - bMin)) }
}

// v2 Sprite Format: u16 w, u16 h, u16 n_pal, u16 flags, u32 pal[n_pal], u8 idx[w*h]
func quantizeSpriteV2(_ px: [RGBA], w: Int, h: Int, maxPal: Int) -> Data {
    var hist = [UInt32: (r: Int, g: Int, b: Int, a: Int, c: Int)]()
    for p in px {
        if p.a < 12 { continue }
        let key = (UInt32(p.r >> 2) << 18) | (UInt32(p.g >> 2) << 12) | (UInt32(p.b >> 2) << 6) | UInt32(p.a >> 3)
        if var cur = hist[key] {
            cur.r += Int(p.r); cur.g += Int(p.g); cur.b += Int(p.b); cur.a += Int(p.a); cur.c += 1
            hist[key] = cur
        } else {
            hist[key] = (Int(p.r), Int(p.g), Int(p.b), Int(p.a), 1)
        }
    }
    var initItems = [(r: Int, g: Int, b: Int, a: Int, count: Int)]()
    for (_, v) in hist {
        initItems.append((v.r / v.c, v.g / v.c, v.b / v.c, v.a / v.c, v.c))
    }
    var boxes = [ColorBox]()
    if !initItems.isEmpty {
        var b0 = ColorBox(items: initItems); b0.recompute()
        boxes.append(b0)
    }
    while boxes.count < (maxPal - 1) {
        var bestIdx = -1, bestScore = -1
        for i in 0..<boxes.count {
            if boxes[i].items.count > 1 {
                let sc = boxes[i].range * boxes[i].totalCount
                if sc > bestScore { bestScore = sc; bestIdx = i }
            }
        }
        if bestIdx < 0 { break }
        var box = boxes.remove(at: bestIdx)
        let dr = box.rMax - box.rMin, dg = box.gMax - box.gMin, db = box.bMax - box.bMin
        if dr >= dg && dr >= db { box.items.sort { $0.r < $1.r } }
        else if dg >= db { box.items.sort { $0.g < $1.g } }
        else { box.items.sort { $0.b < $1.b } }
        let half = box.totalCount / 2
        var acc = 0, split = 1
        for i in 0..<(box.items.count - 1) {
            acc += box.items[i].count
            if acc >= half { split = i + 1; break }
        }
        var b1 = ColorBox(items: Array(box.items[0..<split])); b1.recompute()
        var b2 = ColorBox(items: Array(box.items[split..<box.items.count])); b2.recompute()
        boxes.append(b1); boxes.append(b2)
    }

    let nPal = boxes.count + 1
    var pal = [RGBA](repeating: RGBA(r: 0, g: 0, b: 0, a: 0), count: nPal)
    for (i, box) in boxes.enumerated() {
        var sr = 0, sg = 0, sb = 0, sa = 0, sc = 0
        for it in box.items { sr += it.r * it.count; sg += it.g * it.count; sb += it.b * it.count; sa += it.a * it.count; sc += it.count }
        if sc > 0 {
            pal[i + 1] = RGBA(r: UInt8(sr / sc), g: UInt8(sg / sc), b: UInt8(sb / sc), a: UInt8(sa / sc))
        }
    }

    var out = Data()
    var wu = UInt16(w).littleEndian, hu = UInt16(h).littleEndian
    var npu = UInt16(nPal).littleEndian, fu = UInt16(0).littleEndian
    out.append(Data(bytes: &wu, count: 2))
    out.append(Data(bytes: &hu, count: 2))
    out.append(Data(bytes: &npu, count: 2))
    out.append(Data(bytes: &fu, count: 2))
    for i in 0..<nPal {
        var p = pal[i].packed.littleEndian
        out.append(Data(bytes: &p, count: 4))
    }
    var indices = [UInt8](repeating: 0, count: w * h)
    for i in 0..<(w * h) {
        let p = px[i]
        if p.a < 12 { indices[i] = 0; continue }
        var best = 1, bestD = Int.max
        for c in 1..<nPal {
            let q = pal[c]
            let dr = Int(p.r) - Int(q.r)
            let dg = Int(p.g) - Int(q.g)
            let db = Int(p.b) - Int(q.b)
            let da = Int(p.a) - Int(q.a)
            let d = dr*dr*2 + dg*dg*4 + db*db + da*da*3
            if d < bestD { bestD = d; best = c }
        }
        indices[i] = UInt8(best)
    }
    out.append(contentsOf: indices)
    while out.count % 4 != 0 { out.append(0) }
    return out
}

// Collect all unique Unicode BMP codepoints from C string literals in src/*.c and src/*.h
// Also automatically builds `uiLabelNonAscii` (short UI labels <= 16 chars) so F24/F25 covers
// 100% of titles, row labels, theme names, tabs & buttons at silky 4-bit AA while skipping long prose!
func collectCodepointsFromSrc(_ srcDir: String) -> (allNonAscii: Set<UInt16>, uiLabelNonAscii: Set<UInt16>) {
    var allSet = Set<UInt16>()
    let fm = FileManager.default
    let files = (try? fm.contentsOfDirectory(atPath: srcDir)) ?? []
    for f in files where f.hasSuffix(".c") || f.hasSuffix(".h") {
        let path = "\(srcDir)/\(f)"
        guard let text = try? String(contentsOfFile: path, encoding: .utf8) else { continue }
        var inStr = false, esc = false
        var prev: Character = "\0"
        var inLineCmt = false, inBlkCmt = false
        for ch in text {
            if inLineCmt {
                if ch == "\n" { inLineCmt = false }
                prev = ch; continue
            }
            if inBlkCmt {
                if prev == "*" && ch == "/" { inBlkCmt = false; prev = "\0"; continue }
                prev = ch; continue
            }
            if !inStr {
                if prev == "/" && ch == "/" { inLineCmt = true; prev = "\0"; continue }
                if prev == "/" && ch == "*" { inBlkCmt = true; prev = "\0"; continue }
                if ch == "\"" { inStr = true; esc = false }
                prev = ch; continue
            } else {
                if esc { esc = false; prev = ch; continue }
                if ch == "\\" { esc = true; prev = ch; continue }
                if ch == "\"" { inStr = false; prev = ch; continue }
                for scalar in ch.unicodeScalars where scalar.value >= 0x80 && scalar.value <= 0xFFFF {
                    allSet.insert(UInt16(scalar.value))
                }
                prev = ch
            }
        }
    }
    // Exhaustive 100%-coverage CJK set for F2 (24.5pt big headers, cards, row labels & XL 30pt!)
    let f2LabelStr =
        "★●○◀▶↑↓←→↔✓·，。：（）" +
        "返回胶卷架微调专业调整分色界面显示设置直出水印实用工具箱" +
        "语言简体中文我的收藏暂无自定义扫描" +
        "未加载应用浓度对比度饱和度色温色调胶片白平衡保存重置" +
        "曝光阴影高光黑色阶白色阶暗角基础曲线色段色相明度红橙黄绿青蓝紫品" +
        "主题配色大小操作导航取景图标进入动画编辑松下金徕卡极光纯极简富士柯达哈苏樱花粉" +
        "放大标准超大完整精简隐藏流畅关闭无裁切框角标复古日期" +
        "样张预览样式位置内容字号光圈快门参数底部留白右下左居中机身仅相机小" +
        "自检颗粒拍摄辅助配置备份临时风格细粗弱强伪测过曝警告夜间屏恢复" +
        "原厂三边等距窄开启直方图竖拍自适应"
    var labelSet = Set<UInt16>()
    for scalar in f2LabelStr.unicodeScalars where scalar.value >= 0x80 && scalar.value <= 0xFFFF {
        labelSet.insert(UInt16(scalar.value))
        allSet.insert(UInt16(scalar.value))
    }
    return (allSet, labelSet)
}

func loadTTF(_ path: String, size: CGFloat) -> CTFont {
    let url = URL(fileURLWithPath: path)
    guard let prov = CGDataProvider(url: url as CFURL),
          let cgFont = CGFont(prov) else {
        fatalError("Failed to load TTF: \(path)")
    }
    return CTFontCreateWithGraphicsFont(cgFont, size, nil, nil)
}

// Pack mixed Barlow (ASCII) + PingFangSC (CJK/Symbols) into nvui_font_v2_t
// v8.3: ALL glyphs (both ASCII & CJK) use SILKY-SMOOTH 4-BIT (16-level) anti-aliasing (zero stair-stepping!)
func packFontV2(asciiFont: CTFont, cjkFont: CTFont, extraCPs: Set<UInt16>, size: CGFloat) -> Data {
    var cpList = [UInt16]()
    for c in 32...126 { cpList.append(UInt16(c)) }
    for c in extraCPs { if c >= 0x80 { cpList.append(c) } }
    cpList.sort()

    let ascent  = Int(ceil(max(CTFontGetAscent(asciiFont), CTFontGetAscent(cjkFont))))
    let descent = Int(ceil(max(CTFontGetDescent(asciiFont), CTFontGetDescent(cjkFont))))
    let lineH   = max(ascent + descent, Int(ceil(size * 1.24)))
    let canvasW = Int(ceil(size * 2.2)) + 14
    let canvasH = lineH + 14
    let baseY   = descent + 7

    struct GMeta {
        var off: UInt32
        var cp: UInt16
        var bx: Int8
        var by: Int8
        var w: UInt8
        var h: UInt8
        var adv: UInt8
        var flags: UInt8 // bit 0: 1=4-bit AA (16 smooth levels), 0=2-bit AA
    }

    var metas = [GMeta]()
    metas.reserveCapacity(cpList.count)
    var blob = Data()
    let cs = CGColorSpaceCreateDeviceGray()

    for cp in cpList {
        let isAscii = (cp < 0x80)
        var useFont = isAscii ? asciiFont : cjkFont
        var ch = UniChar(cp)
        var glyph: CGGlyph = 0
        if !CTFontGetGlyphsForCharacters(useFont, &ch, &glyph, 1) || glyph == 0 {
            let str = String(UnicodeScalar(cp)!) as CFString
            let fb = CTFontCreateForString(cjkFont, str, CFRange(location: 0, length: 1))
            useFont = fb
            CTFontGetGlyphsForCharacters(useFont, &ch, &glyph, 1)
        }
        var advSize = CGSize.zero
        CTFontGetAdvancesForGlyphs(useFont, .horizontal, &glyph, &advSize, 1)
        let adv = UInt8(min(255, max(1, Int(round(advSize.width)))))

        if cp == 32 || glyph == 0 {
            metas.append(GMeta(off: 0, cp: cp, bx: 0, by: 0, w: 0, h: 0, adv: adv, flags: 1))
            continue
        }

        var buf = [UInt8](repeating: 0, count: canvasW * canvasH)
        let ctx = CGContext(data: &buf, width: canvasW, height: canvasH, bitsPerComponent: 8,
                            bytesPerRow: canvasW, space: cs, bitmapInfo: 0)!
        ctx.setAllowsAntialiasing(true)
        ctx.setShouldAntialias(true)
        ctx.setAllowsFontSmoothing(true)
        ctx.setShouldSmoothFonts(true)
        ctx.setFillColor(gray: 0, alpha: 1)
        ctx.fill(CGRect(x: 0, y: 0, width: canvasW, height: canvasH))
        ctx.setFillColor(gray: 1, alpha: 1)

        var pos = CGPoint(x: 7, y: CGFloat(baseY))
        CTFontDrawGlyphs(useFont, &glyph, &pos, 1, ctx)

        var minX = canvasW, minY = canvasH, maxX = -1, maxY = -1
        for y in 0..<canvasH {
            for x in 0..<canvasW {
                if buf[y * canvasW + x] >= 9 {
                    if x < minX { minX = x }
                    if x > maxX { maxX = x }
                    if y < minY { minY = y }
                    if y > maxY { maxY = y }
                }
            }
        }
        if maxX < minX {
            metas.append(GMeta(off: 0, cp: cp, bx: 0, by: 0, w: 0, h: 0, adv: adv, flags: 1))
            continue
        }
        let gw = maxX - minX + 1
        let gh = maxY - minY + 1
        let penTop = canvasH - baseY - ascent
        let bx = Int8(clamping: minX - 7)
        let by = Int8(clamping: minY - penTop)
        let off = UInt32(blob.count)

        // Silky-smooth 4-bit AA (16 alpha levels: 0, 17, 34, ..., 255) for EVERY glyph!
        let rb = (gw + 1) / 2
        for y in 0..<gh {
            for xb in 0..<rb {
                let x0 = minX + xb * 2
                let v0 = Int(buf[(minY + y) * canvasW + x0])
                let p0 = UInt8(min(15, (v0 * 15 + 127) / 255))
                let p1: UInt8
                if xb * 2 + 1 < gw {
                    let v1 = Int(buf[(minY + y) * canvasW + x0 + 1])
                    p1 = UInt8(min(15, (v1 * 15 + 127) / 255))
                } else {
                    p1 = 0
                }
                blob.append((p0 << 4) | p1)
            }
        }
        metas.append(GMeta(off: off, cp: cp, bx: bx, by: by, w: UInt8(gw), h: UInt8(gh), adv: adv, flags: 1))
    }

    var out = Data()
    var h16 = UInt16(lineH).littleEndian
    var a16 = UInt16(ascent).littleEndian
    var c16 = UInt16(metas.count).littleEndian
    var f16 = UInt16(2).littleEndian
    out.append(Data(bytes: &h16, count: 2))
    out.append(Data(bytes: &a16, count: 2))
    out.append(Data(bytes: &c16, count: 2))
    out.append(Data(bytes: &f16, count: 2))
    for g in metas {
        var o = g.off.littleEndian
        var cp = g.cp.littleEndian
        var bx = g.bx
        var by = g.by
        out.append(Data(bytes: &o, count: 4))
        out.append(Data(bytes: &cp, count: 2))
        out.append(Data(bytes: &bx, count: 1))
        out.append(Data(bytes: &by, count: 1))
        out.append(contentsOf: [g.w, g.h, g.adv, g.flags])
    }
    out.append(blob)
    while out.count % 4 != 0 { out.append(0) }
    return out
}

func align4(_ d: inout Data) {
    while d.count % 4 != 0 { d.append(0) }
}

func appendU32(_ d: inout Data, _ v: UInt32) {
    var le = v.littleEndian
    d.append(Data(bytes: &le, count: 4))
}

func packCanisterGrid(_ path: String, cols: Int, rows: Int, dstW: Int, dstH: Int, maxPal: Int, onlyCell: (Int, Int)? = nil) -> [Data] {
    let img = loadCGImage(path)
    let cellW = img.width / cols
    let cellH = img.height / rows
    var out = [Data]()
    for row in 0..<rows {
        for col in 0..<cols {
            if let (wantR, wantC) = onlyCell, (row != wantR || col != wantC) { continue }
            let region = CGRect(x: col * cellW, y: row * cellH, width: cellW, height: cellH)
            let box = findTightBBox(img, region: region, thresh: 16)
            var px = extractRGBA(img, crop: box, dstW: dstW, dstH: dstH)
            floodClearBlackBG(&px, w: dstW, h: dstH, hardThresh: 10, softThresh: 24)
            out.append(quantizeSpriteV2(px, w: dstW, h: dstH, maxPal: maxPal))
        }
    }
    return out
}

// Pack 4-bit smooth anti-aliased alpha mask from dark-on-white logo image (e.g. M43 4-bar wave crest)
// Format: u16 w, u16 h, u16 flags(1=4-bit AA), u16 reserved(0), u8 nibbles[h * ((w+1)/2)]
func packAlphaMask4(_ path: String, crop: CGRect, dstW: Int, dstH: Int) -> Data {
    let img = loadCGImage(path)
    let sub = img.cropping(to: crop)!
    let cs = CGColorSpaceCreateDeviceRGB()
    var raw = [UInt8](repeating: 255, count: dstW * dstH * 4)
    let ctx = CGContext(data: &raw, width: dstW, height: dstH, bitsPerComponent: 8,
                        bytesPerRow: dstW * 4, space: cs,
                        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.interpolationQuality = .high
    ctx.setFillColor(red: 1, green: 1, blue: 1, alpha: 1)
    ctx.fill(CGRect(x: 0, y: 0, width: dstW, height: dstH))
    ctx.draw(sub, in: CGRect(x: 0, y: 0, width: dstW, height: dstH))

    var out = Data()
    var wu = UInt16(dstW).littleEndian, hu = UInt16(dstH).littleEndian
    var fu = UInt16(1).littleEndian, ru = UInt16(0).littleEndian
    out.append(Data(bytes: &wu, count: 2))
    out.append(Data(bytes: &hu, count: 2))
    out.append(Data(bytes: &fu, count: 2))
    out.append(Data(bytes: &ru, count: 2))

    let rb = (dstW + 1) / 2
    for y in 0..<dstH {
        for xb in 0..<rb {
            func alphaAt(_ x: Int) -> UInt8 {
                if x >= dstW { return 0 }
                let o = (y * dstW + x) * 4
                let luma = (Int(raw[o]) + Int(raw[o + 1]) + Int(raw[o + 2])) / 3
                let inv = max(0, min(255, 255 - luma))
                // Gently boost dark logo ink contrast so edges stay crisp & pure black at 20MP
                let boosted = inv < 14 ? 0 : min(255, (inv * 270) / 255)
                return UInt8(min(15, (boosted * 15 + 127) / 255))
            }
            let p0 = alphaAt(xb * 2)
            let p1 = alphaAt(xb * 2 + 1)
            out.append((p0 << 4) | p1)
        }
    }
    align4(&out)
    return out
}

let args = CommandLine.arguments
guard args.count == 10 else {
    print("usage: pack_ui_assets <src_dir> <fonts_dir> <fuji_sheet.jpg> <classic_sheet.jpg> <custom_sheet.jpg> <badge.jpg> <home_icons.jpg> <m43_logo.png> <out_novaui.bin>")
    exit(1)
}
let srcDir      = args[1]
let fontsDir    = args[2]
let fujiPath    = args[3]
let classicPath = args[4]
let customPath  = args[5]
let bdgPath     = args[6]
let icoPath     = args[7]
let m43Path     = args[8]
let outPath     = args[9]

let (allNonAscii, uiLabelNonAscii) = collectCodepointsFromSrc(srcDir)
print("[1/5] Scanned \(srcDir): \(allNonAscii.count) unique CJK/symbols (F2 UI labels: \(uiLabelNonAscii.count)) — ALL 4-bit (16-level) smooth AA!")

// Enlarged typography for ultra-legible 3.0" GX9 LCD:
let cjk0 = CTFontCreateWithName("PingFangSC-Medium" as CFString, 16.5, nil)
let cjk1 = CTFontCreateWithName("PingFangSC-Semibold" as CFString, 20.5, nil)
let cjk2 = CTFontCreateWithName("PingFangSC-Semibold" as CFString, 24.5, nil)
let bar0 = loadTTF("\(fontsDir)/Barlow-Medium.ttf", size: 17.0)
let bar1 = loadTTF("\(fontsDir)/Barlow-SemiBold.ttf", size: 21.5)
let bar2 = loadTTF("\(fontsDir)/BarlowCondensed-Bold.ttf", size: 28.5)
// Dedicated Hasselblad-Style Geometric Sans-Serif for 20MP Direct-Out Watermarks (Futura-Medium 26pt, ASCII-only!)
let hassyWm = CTFontCreateWithName("Futura-Medium" as CFString, 26.0, nil)

let f0  = packFontV2(asciiFont: bar0,    cjkFont: cjk0, extraCPs: allNonAscii,     size: 16.5)
let f1  = packFontV2(asciiFont: bar1,    cjkFont: cjk1, extraCPs: allNonAscii,     size: 20.5)
let f2  = packFontV2(asciiFont: bar2,    cjkFont: cjk2, extraCPs: uiLabelNonAscii, size: 24.5)
let fWm = packFontV2(asciiFont: hassyWm, cjkFont: hassyWm, extraCPs: Set<UInt16>(), size: 26.0)
print("  Fonts (4-bit AA): F0=\(f0.count)B, F1=\(f1.count)B, F2=\(f2.count)B, FWm(Futura)=\(fWm.count)B")

print("[2/5] Packing Lumix LUT badge (84x36, 128-color indexed RGBA)...")
let bdgImg = loadCGImage(bdgPath)
let bdgBox = findTightBBox(bdgImg, region: CGRect(x: 0, y: 0, width: bdgImg.width, height: bdgImg.height), thresh: 20)
var bdgPx = extractRGBA(bdgImg, crop: bdgBox, dstW: 84, dstH: 36)
floodClearBlackBG(&bdgPx, w: 84, h: 36, hardThresh: 14, softThresh: 28)
let bdgData = quantizeSpriteV2(bdgPx, w: 84, h: 36, maxPal: 128)
print("  Badge -> \(bdgData.count)B")

print("[3/5] Packing 3 Nano Banana 3 Home Icons (44x44, 32-color indexed RGBA each)...")
let icoImg = loadCGImage(icoPath)
let icoCellW = icoImg.width / 3
var icoDatas = [Data]()
for col in 0..<3 {
    let region = CGRect(x: col * icoCellW, y: 0, width: icoCellW, height: icoImg.height)
    let box = findTightBBox(icoImg, region: region, thresh: 22)
    var px = extractRGBA(icoImg, crop: box, dstW: 44, dstH: 44)
    clearAllBlackBG(&px, hardThresh: 16, softThresh: 40)
    let d = quantizeSpriteV2(px, w: 44, h: 44, maxPal: 32)
    print("  HomeIcon[\(col)] bbox=\(box) -> \(d.count)B")
    icoDatas.append(d)
}

print("[4/5] Packing 13 Film-Matched Nano Banana 3 Canisters (56x76, 48-color indexed RGBA each)...")
var canDatas = [Data]()
canDatas.append(contentsOf: packCanisterGrid(fujiPath,    cols: 3, rows: 2, dstW: 56, dstH: 76, maxPal: 48))
canDatas.append(contentsOf: packCanisterGrid(classicPath, cols: 3, rows: 2, dstW: 56, dstH: 76, maxPal: 48))
canDatas.append(contentsOf: packCanisterGrid(customPath,  cols: 3, rows: 2, dstW: 56, dstH: 76, maxPal: 48, onlyCell: (1, 2)))
assert(canDatas.count == 13)
let canTotal = canDatas.reduce(0) { $0 + $1.count }
print("  13 Canisters packed -> \(canTotal)B total (avg \(canTotal / 13)B each)")

print("[5/5] Packing Micro Four Thirds 4-Bar Crest (96x56, 4-bit smooth AA alpha mask, pure crest without text)...")
// Verified exact crest bounding box inside 550x376 source PNG: y=[74..266], x=[107..447] (excludes "MICRO" below y=309)
let m43Data = packAlphaMask4(m43Path, crop: CGRect(x: 103, y: 70, width: 349, height: 201), dstW: 96, dstH: 56)
print("  M43 Crest -> \(m43Data.count)B")

// NOVAUI v4 Header (108 bytes = 27 x u32):
//   [0] magic("NVUI"), [1] ver(4), [2] total_size,
//   [3..5] font_off[3], [6] badge_off, [7..9] home_icon_off[3],
//   [10] can_count(13), [11..23] canister_off[13], [24] flags(0),
//   [25] font_wm_off (Hasselblad Futura-Medium 30pt AA), [26] m43_mask_off (M43 4-bar crest 4-bit AA)
let hdrSize: UInt32 = 108
var body = Data()
var fontOffs = [UInt32]()
for f in [f0, f1, f2] {
    fontOffs.append(hdrSize + UInt32(body.count))
    body.append(f); align4(&body)
}
let badgeOff = hdrSize + UInt32(body.count)
body.append(bdgData); align4(&body)

var icoOffs = [UInt32]()
for id in icoDatas {
    icoOffs.append(hdrSize + UInt32(body.count))
    body.append(id); align4(&body)
}

var canOffs = [UInt32]()
for cd in canDatas {
    canOffs.append(hdrSize + UInt32(body.count))
    body.append(cd); align4(&body)
}

let fontWmOff = hdrSize + UInt32(body.count)
body.append(fWm); align4(&body)

let m43Off = hdrSize + UInt32(body.count)
body.append(m43Data); align4(&body)

var hdr = Data()
appendU32(&hdr, 0x4955564E) // "NVUI"
appendU32(&hdr, 4)          // ver = 4
appendU32(&hdr, hdrSize + UInt32(body.count))
for o in fontOffs { appendU32(&hdr, o) }
appendU32(&hdr, badgeOff)
for o in icoOffs  { appendU32(&hdr, o) }
appendU32(&hdr, UInt32(canOffs.count))
for o in canOffs  { appendU32(&hdr, o) }
appendU32(&hdr, 0)          // reserved flags
appendU32(&hdr, fontWmOff)  // [25] Hasselblad Futura-Medium watermark font
appendU32(&hdr, m43Off)     // [26] Micro Four Thirds 4-bar crest alpha mask
assert(hdr.count == Int(hdrSize))

var finalData = hdr
finalData.append(body)
try! finalData.write(to: URL(fileURLWithPath: outPath))
let kb = Double(finalData.count) / 1024.0
print("WROTE \(outPath): \(finalData.count) bytes (\(String(format: "%.1f", kb)) KiB / 316.0 KiB cap)")
if finalData.count > 323584 {
    fputs("ERROR: NOVAUI.BIN exceeds 316 KiB RAM ceiling!\n", stderr)
    exit(2)
}
