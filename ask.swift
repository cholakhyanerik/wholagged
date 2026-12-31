import AppKit
import UniformTypeIdentifiers
setbuf(stdout, nil)
let began = Date()
print("swift, no Qt: asking macOS for the generic app icon")
let icon = NSWorkspace.shared.icon(for: UTType.applicationBundle)
print("swift, no Qt: answered in", Date().timeIntervalSince(began), "s", icon.size)
