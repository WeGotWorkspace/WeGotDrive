// swift-tools-version: 6.2
import PackageDescription

// Every target uses `strict`. scripts/checks/swift_settings.py fails when a
// target does not, or when the language mode drops below Swift 6.
let strict: [SwiftSetting] = [
    .treatAllWarnings(as: .error)
]

let package = Package(
    name: "files-client",
    // Provisional: the spike built its core for iOS 17. `client-repo-bootstrap` confirms the minimums.
    platforms: [.macOS(.v14), .iOS(.v17)],
    products: [
        .library(name: "WGWCore", targets: ["WGWCore"])
    ],
    targets: [
        .target(name: "WGWCore", swiftSettings: strict),
        .testTarget(name: "WGWCoreTests", dependencies: ["WGWCore"], swiftSettings: strict),
    ],
    swiftLanguageModes: [.v6]
)
