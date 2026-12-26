using Robust.Shared.Maths;

namespace Content.Client.CMU14.ThreeD.Scene;

internal static class CMU3DRockColor
{
    // Only exact live colors select a baked cap. Fades retain the ordinary live tint path.
    public static string? Pose(string model, Color color)
    {
        if (model is not ("CMU3DPlanetRMCRockColourable1" or "CMU3DPlanetRMCRockColourable3" or
            "CMU3DPlanetRMCRockColourable4" or "CMU3DPlanetRMCRockColourable5"))
            return null;

        if (color == new Color(89, 81, 65, 255))
            return model + "Tint595141";

        return model == "CMU3DPlanetRMCRockColourable1" && color == new Color(89, 65, 65, 255)
            ? model + "Tint594141"
            : null;
    }
}
