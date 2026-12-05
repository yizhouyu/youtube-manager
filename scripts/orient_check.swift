// Orientation cues via macOS Vision, for scripts/orient_check.py.
// Usage: swift scripts/orient_check.swift <image>...
// Prints one JSON object per image: {"path", "text_chars", "text_conf", "faces", "face_conf"}.
// Upright frames usually give more confidently recognised text and more (and more confident) faces.
import Vision
import AppKit
import Foundation

for path in CommandLine.arguments.dropFirst() {
    var chars = 0
    var tconf = 0.0
    var faces = 0
    var fconf = 0.0
    if let img = NSImage(contentsOfFile: path),
       let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) {
        let tr = VNRecognizeTextRequest()
        tr.recognitionLevel = .accurate
        tr.usesLanguageCorrection = false
        let fr = VNDetectFaceRectanglesRequest()
        try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([tr, fr])
        for o in tr.results ?? [] {
            if let c = o.topCandidates(1).first, c.confidence >= 0.5 {
                let n = c.string.filter { $0.isLetter || $0.isNumber }.count
                chars += n
                tconf += Double(c.confidence) * Double(n)
            }
        }
        for f in fr.results ?? [] {
            if f.confidence >= 0.6 { faces += 1; fconf += Double(f.confidence) }
        }
    }
    let obj: [String: Any] = ["path": path, "text_chars": chars, "text_conf": tconf, "faces": faces, "face_conf": fconf]
    if let d = try? JSONSerialization.data(withJSONObject: obj), let s = String(data: d, encoding: .utf8) {
        print(s)
    }
}
