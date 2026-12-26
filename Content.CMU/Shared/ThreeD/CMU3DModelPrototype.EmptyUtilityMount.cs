using Robust.Shared.Serialization.Manager.Attributes;

namespace Content.Shared.CMU14.ThreeD;

public sealed partial class CMU3DModelPrototype
{
    /// <summary>Only show the authored base while the native dropship utility point is provably empty.</summary>
    [DataField]
    public bool EmptyUtilityMount;
}
