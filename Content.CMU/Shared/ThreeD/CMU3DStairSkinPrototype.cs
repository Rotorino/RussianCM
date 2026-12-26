using System.Numerics;
using Robust.Shared.Prototypes;
using Robust.Shared.Serialization.Manager.Attributes;

namespace Content.Shared.CMU14.ThreeD;

/// <summary>Directional RSI strips for the twelve solids generated from a physical stair curve.</summary>
[Prototype("cmu3DStairSkin")]
public sealed partial class CMU3DStairSkinPrototype : IPrototype
{
    [IdDataField] public string ID { get; private set; } = string.Empty;
    [DataField(required: true)] public string ReferenceRsi = string.Empty;
    [DataField(required: true)] public string ReferenceState = string.Empty;
    [DataField] public Vector2 SourceOffset;
    [DataField] public Color SourceTint = Color.White;
    [DataField] public bool RotatingSingleFrame;
    [DataField] public Dictionary<string, int> EmptyStrips = new();
    [DataField(required: true)] public Dictionary<string, ProtoId<CMU3DSurfacePrototype>[]> Strips = new();
}
