import Testing
import WGWCore

@Suite("Synthetic item identifiers")
struct SyntheticItemTests {
    @Test(
        "Only identifiers with the wgw: prefix are synthetic",
        arguments: [
            ("wgw:root", true),
            ("wgw:shared", true),
            ("n-4f2a", false),
            ("WGW:root", false),
            ("x-wgw:root", false),
            ("", false),
        ]
    )
    func prefixDecides(identifier: String, expected: Bool) {
        #expect(SyntheticItem.isSynthetic(identifier) == expected)
    }
}
