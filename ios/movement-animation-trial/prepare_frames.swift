#!/usr/bin/swift
import AppKit
import Foundation

let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
let baseURL = root.appendingPathComponent("data/core/images/units/elves-wood/archer.png")
let aiURL = URL(fileURLWithPath: CommandLine.arguments[2])
let procOut = root.appendingPathComponent("data/core/images/units/elves-wood/archer-movement-procedural", isDirectory: true)
let aiOut = root.appendingPathComponent("data/core/images/units/elves-wood/archer-movement-ai", isDirectory: true)
try FileManager.default.createDirectory(at: procOut, withIntermediateDirectories: true)
try FileManager.default.createDirectory(at: aiOut, withIntermediateDirectories: true)

func bitmap(_ url: URL) throws -> NSBitmapImageRep {
    guard let image = NSImage(contentsOf: url), let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        throw NSError(domain: "movement-trial", code: 1, userInfo: [NSLocalizedDescriptionKey: "cannot open \(url)"])
    }
    return NSBitmapImageRep(cgImage: cg)
}
func rgba(_ rep: NSBitmapImageRep, _ x: Int, _ y: Int) -> NSColor {
    (rep.colorAt(x: x, y: y) ?? .clear).usingColorSpace(.deviceRGB) ?? .clear
}
func save(_ pixels: [(UInt8,UInt8,UInt8,UInt8)], _ url: URL) throws {
    let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 72, pixelsHigh: 72, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    for y in 0..<72 { for x in 0..<72 {
        let (r,g,b,a) = pixels[y*72+x]
        rep.setColor(NSColor(calibratedRed: CGFloat(r)/255, green: CGFloat(g)/255, blue: CGFloat(b)/255, alpha: CGFloat(a)/255), atX: x, y: y)
    }}
    try rep.representation(using: .png, properties: [:])!.write(to: url)
}
func px(_ c: NSColor) -> (UInt8,UInt8,UInt8,UInt8) {
    (UInt8((c.redComponent*255).rounded()), UInt8((c.greenComponent*255).rounded()), UInt8((c.blueComponent*255).rounded()), UInt8((c.alphaComponent*255).rounded()))
}

// Procedural cycle: translate only existing source pixels. The lower-body
// strip shifts one pixel in alternating phases; the whole sprite bobs 0/1 px.
let base = try bitmap(baseURL)
precondition(base.pixelsWide == 72 && base.pixelsHigh == 72)
let bob = [0, -1, 0, 1, 0, -1]
let leg = [0, 1, 0, -1, 0, 1]
for frame in 1...6 {
    var pixels = Array(repeating: (UInt8(0),UInt8(0),UInt8(0),UInt8(0)), count: 72*72)
    let dy = bob[frame-1], dx = leg[frame-1]
    for y in 0..<72 { for x in 0..<72 {
        let sourceY = y - dy
        let sourceX = x - ((y >= 49) ? dx : 0)
        if sourceX >= 0 && sourceX < 72 && sourceY >= 0 && sourceY < 72 { pixels[y*72+x] = px(rgba(base, sourceX, sourceY)) }
    }}
    try save(pixels, procOut.appendingPathComponent(String(format: "archer-proc-%02d.png", frame)))
}

// AI sheet is 6 equal horizontal cells. The generation tool rendered its
// checkerboard transparency preview into RGB, so remove only edge-connected
// neutral background pixels, then nearest-neighbour fit each pose to 72x72.
let sheet = try bitmap(aiURL)
precondition(sheet.pixelsWide % 6 == 0)
let cellW = sheet.pixelsWide / 6
for frame in 0..<6 {
    let x0 = frame * cellW
    var isBG = Array(repeating: false, count: cellW * sheet.pixelsHigh)
    for y in 0..<sheet.pixelsHigh { for x in 0..<cellW {
        let c = rgba(sheet, x0+x, y)
        let lo = min(c.redComponent, c.greenComponent, c.blueComponent)
        let hi = max(c.redComponent, c.greenComponent, c.blueComponent)
        isBG[y*cellW+x] = (hi-lo < 0.075 && (c.redComponent+c.greenComponent+c.blueComponent)/3 > 0.42)
    }}
    var visited = Array(repeating: false, count: isBG.count)
    var queue: [(Int,Int)] = []
    for x in 0..<cellW { queue.append((x,0)); queue.append((x,sheet.pixelsHigh-1)) }
    for y in 0..<sheet.pixelsHigh { queue.append((0,y)); queue.append((cellW-1,y)) }
    var q = 0
    while q < queue.count {
        let (x,y) = queue[q]; q += 1
        if x < 0 || x >= cellW || y < 0 || y >= sheet.pixelsHigh { continue }
        let i = y*cellW+x
        if visited[i] || !isBG[i] { continue }
        visited[i] = true
        queue.append((x-1,y)); queue.append((x+1,y)); queue.append((x,y-1)); queue.append((x,y+1))
    }
    var minX=cellW, minY=sheet.pixelsHigh, maxX = -1, maxY = -1
    for y in 0..<sheet.pixelsHigh { for x in 0..<cellW where !visited[y*cellW+x] {
        minX=min(minX,x); minY=min(minY,y); maxX=max(maxX,x); maxY=max(maxY,y)
    }}
    guard maxX >= minX && maxY >= minY else { throw NSError(domain:"movement-trial",code:2) }
    let cropW=maxX-minX+1, cropH=maxY-minY+1
    let scale=min(68.0/Double(cropW), 68.0/Double(cropH))
    let outW=max(1,Int((Double(cropW)*scale).rounded())), outH=max(1,Int((Double(cropH)*scale).rounded()))
    let offX=(72-outW)/2, offY=(72-outH)/2
    var pixels=Array(repeating:(UInt8(0),UInt8(0),UInt8(0),UInt8(0)),count:72*72)
    for y in 0..<outH { for x in 0..<outW {
        let sx=minX + min(cropW-1, Int(Double(x)/scale))
        let sy=minY + min(cropH-1, Int(Double(y)/scale))
        let i=sy*cellW+sx
        if !visited[i] { pixels[(offY+y)*72+offX+x] = px(rgba(sheet,x0+sx,sy)) }
    }}
    try save(pixels, aiOut.appendingPathComponent(String(format:"archer-ai-%02d.png", frame+1)))
}
print("wrote 6 procedural and 6 AI-assisted 72x72 frames")
