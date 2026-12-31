ObjC.import("AppKit"); ObjC.import("UniformTypeIdentifiers");
const icon = $.NSWorkspace.sharedWorkspace.iconForContentType($.UTType.typeWithIdentifier("com.apple.application-bundle"));
"macOS gave its own icon: " + (icon.isNil() ? "nil" : icon.size.width);
