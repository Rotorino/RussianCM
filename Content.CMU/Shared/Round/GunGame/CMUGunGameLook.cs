using Robust.Shared.GameStates;
using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Round.GunGame;

// A missing tint preserves the original artwork. RGB bytes cannot encode transparency.
[Serializable, NetSerializable]
public readonly record struct CMUGunGameTint(byte Red, byte Green, byte Blue)
{
    public Color Color => new(Red, Green, Blue);
    public static CMUGunGameTint From(Color color) => new(color.RByte, color.GByte, color.BByte);
}

[Serializable, NetSerializable]
public readonly record struct CMUGunGameGarment(byte Style, CMUGunGameTint? Tint = null)
{
    public Color Color => Tint?.Color ?? Color.White;
}

[Serializable, NetSerializable]
public readonly record struct CMUGunGameLook(
    CMUGunGameGarment Uniform,
    CMUGunGameGarment Jacket,
    CMUGunGameGarment Head,
    CMUGunGameGarment Mask,
    CMUGunGameGarment Eyes,
    CMUGunGameGarment Shoes,
    CMUGunGameGarment Gloves,
    CMUGunGameTint? Xeno,
    CMUGunGameGarment Hair = default)
{
    // Keep dark caste sprites visible even when a player picks black.
    public Color XenoColor
    {
        get
        {
            var hsv = Color.ToHsv(Xeno?.Color ?? Color.White);
            hsv.Y = Math.Min(hsv.Y, 0.75f);
            hsv.Z = Math.Max(hsv.Z, 0.70f);
            return Color.FromHsv(hsv);
        }
    }

    public bool IsValid =>
        Uniform.Style < CMUGunGameStyles.Uniform.Length &&
        Jacket.Style < CMUGunGameStyles.Jacket.Length &&
        Head.Style < CMUGunGameStyles.Head.Length &&
        Mask.Style < CMUGunGameStyles.Mask.Length &&
        Eyes.Style < CMUGunGameStyles.Eyes.Length &&
        Shoes.Style < CMUGunGameStyles.Shoes.Length &&
        Gloves.Style < CMUGunGameStyles.Gloves.Length &&
        Hair.Style < CMUGunGameStyles.Hair.Length;
}

[Serializable, NetSerializable]
public sealed class CMUGunGameJoinRequest(CMUGunGameLook look) : EntityEventArgs
{
    public readonly CMUGunGameLook Look = look;
}

[Serializable, NetSerializable]
public sealed class CMUGunGameLookRequest(CMUGunGameLook look) : EntityEventArgs
{
    public readonly CMUGunGameLook Look = look;
}

[RegisterComponent, NetworkedComponent, AutoGenerateComponentState(true)]
public sealed partial class CMUGunGameOutfitComponent : Component
{
    [AutoNetworkedField] public CMUGunGameLook Look;
}
