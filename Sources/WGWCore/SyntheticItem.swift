/// Items the client invents because the server has no node for them: the domain
/// root, "Shared with me" and the trash container. Every other item identifier
/// is the server's `node_id`.
public enum SyntheticItem {
    /// Prefix of every synthetic identifier (spec, "Identity and versions").
    public static let prefix = "wgw:"

    /// Whether `identifier` names a synthetic item instead of a server node.
    public static func isSynthetic(_ identifier: String) -> Bool {
        identifier.hasPrefix(prefix)
    }
}
