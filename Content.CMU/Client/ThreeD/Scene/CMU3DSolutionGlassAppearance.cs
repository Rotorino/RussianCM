using Content.Shared.CMU14.ThreeD;

namespace Content.Client.CMU14.ThreeD.Scene;

/// <summary>Reads source layers only. Solution volume, mixing and vessel changes remain source-owned.</summary>
public static class CMU3DSolutionGlassAppearance
{
    internal const string Tanks = "Structures/Storage/tanks.rsi";
    private const string Drinks = "Objects/Consumable/Drinks/";
    private const string CoffeeCup = "_RMC14/Objects/Consumable/Drinks/coffee_cup.rsi";
    private const string PaperCup = "_RMC14/Objects/Consumable/Drinks/water_cup.rsi";
    internal const string Beer = Drinks + "beer.rsi";
    internal const string MedicalBottle = "_RMC14/Objects/Chemistry/bottles.rsi";
    private const string Garden = "Objects/Specific/Chemistry/bottle.rsi";
    private const string Bucket = "_RMC14/Objects/Misc/Janitorial/bucket.rsi";
    internal static bool HasClosure(string? rsi) => rsi is Beer or Drinks + "waterbottle.rsi" or
        Drinks + "absinthebottle.rsi" or Drinks + "rumbottle.rsi" or Drinks + "tequillabottle.rsi";
    internal static bool HasUnmappedBase(string? rsi) =>
        HasClosure(rsi) || rsi is MedicalBottle or Garden or Tanks or CoffeeCup or PaperCup or Bucket or Drinks + "teacup.rsi" or "_RMC14/Objects/Tanks/minitank.rsi" || rsi?.StartsWith(Drinks, StringComparison.Ordinal) == true && rsi[Drinks.Length..] is
            "mug.rsi" or "mug_black.rsi" or "mug_blue.rsi" or
            "mug_dog.rsi" or "mug_heart.rsi" or "mug_metal.rsi" or "mug_red.rsi";

    private static int LayerCount(string? rsi) => rsi switch
    {
        "Objects/Consumable/Drinks/glass_clear.rsi" or "Objects/Consumable/Drinks/shotglass.rsi" or
        Drinks + "glass_coupe_shape.rsi" or Drinks + "jar.rsi" or MedicalBottle => 3,
        "_RMC14/Objects/Consumable/Drinks/drink_glass.rsi" => 2,
        _ when HasUnmappedBase(rsi) => 2,
        _ => 0,
    };

    public static bool TryParts(CMU3DModelPrototype model, IReadOnlyList<CMU3DButtonLayer> layers,
        out IReadOnlyList<CMU3DModelPart> parts, out string key)
    {
        parts = [];
        key = string.Empty;
        var floor = model.ReferenceRsi == Tanks;
        if (floor && (model.ReferencePrototype, model.ReferenceState) is not
            (("WaterCooler", "watercooler-2") or ("GenericTank", "generictank-1")))
            return false;
        if (model.SolutionAppearance is not { } definition || layers.Count is < 2 or > 3 ||
            model.SourceDirections != 1 || model.UseEntityRotation == floor || model.Placement != (floor ? "floor" : "surface") ||
            !floor && model.ReferenceState != (model.ReferenceRsi switch { Garden or MedicalBottle => "bottle-1", CoffeeCup or PaperCup => "icon-0", Bucket => "bucket", _ when HasClosure(model.ReferenceRsi) => "icon_empty", _ => "icon" }) || model.BakedSpriteTint != Color.White ||
            model.ChargerAppearance != null || model.ReagentTankAppearance != null || model.FoamAppearance != null ||
            layers.Count != LayerCount(model.ReferenceRsi) ||
            definition.Layers.Count is < 2 or > 64 || !layers[0].Visible)
            return false;
        List<CMU3DModelPart> result = [];
        var identityKey = string.Empty;
        var identity = new HashSet<string>();
        foreach (var entry in definition.Layers)
            if (entry.Role is not ("Base" or "Fill" or "Overlay") || string.IsNullOrEmpty(entry.Rsi) ||
                string.IsNullOrEmpty(entry.State) || !identity.Add($"{entry.Role}:{entry.Rsi}:{entry.State}"))
                return false;
        for (var index = 0; index < layers.Count; index++)
        {
            var layer = layers[index];
            var role = index switch { 0 => "Base", 1 => "Fill", _ => "Overlay" };
            if (!layer.IdentityTransform || layer.Frame != 0 || !CMU3DReagentTankAppearance.ValidColor(layer.Color))
                return false;
            CMU3DSolutionLayerGeometry? selected = null;
            foreach (var entry in definition.Layers)
                if (entry.Role == role && layer.Rsi?.TrimStart('/') == "Textures/" + entry.Rsi && entry.State == layer.State)
                    selected = entry;
            if (selected == null)
                return false;
            identityKey += $"{role}:{selected.Rsi}:{selected.State}:{layer.Visible}:{layer.Color.ToHex()};";
            if (!layer.Visible)
                continue;
            foreach (var part in selected.Parts)
            {
                if (!part.Valid || !CMU3DReagentTankAppearance.ValidColor(part.Color) || result.Count >= 128)
                    return false;
                var tint = new Color(part.Color.R * layer.Color.R, part.Color.G * layer.Color.G,
                    part.Color.B * layer.Color.B, part.Color.A * layer.Color.A);
                result.Add(new CMU3DModelPart
                {
                    Label = part.Label, Min = part.Min, Max = part.Max, Shape = part.Shape,
                    Yaw = part.Yaw, Pitch = part.Pitch, Surface = part.Surface, SurfaceAxis = part.SurfaceAxis,
                    SingleSided = part.SingleSided,
                    SurfaceFlipU = part.SurfaceFlipU, OmitWhenConnected = part.OmitWhenConnected, Color = tint,
                });
            }
        }
        if (result.Count == 0)
            return false;
        parts = result;
        key = identityKey;
        return true;
    }
}
