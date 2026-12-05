// Face rectangles via macOS Vision. Usage: swift scripts/face_check.swift <image>...
// Prints one JSON object per image: {"path": ..., "w": px, "h": px, "faces": [[x0, y0, x1, y1], ...]}
// Boxes are 0-1 fractions with the origin at the top-left. Used by scripts/face_check.py.
import Vision
import AppKit
import Foundation

for path in CommandLine.arguments.dropFirst() {
    var faces: [[Double]] = []
    var w = 0, h = 0
    if let img = NSImage(contentsOfFile: path),
       let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) {
        w = cg.width; h = cg.height
        let req = VNDetectFaceRectanglesRequest()
        try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
        for f in req.results ?? [] {
            let b = f.boundingBox
            faces.append([Double(b.minX), Double(1 - b.maxY), Double(b.maxX), Double(1 - b.minY)])
        }
    }
    let obj: [String: Any] = ["path": path, "w": w, "h": h, "faces": faces]
    if let d = try? JSONSerialization.data(withJSONObject: obj), let s = String(data: d, encoding: .utf8) {
        print(s)
    }
}
