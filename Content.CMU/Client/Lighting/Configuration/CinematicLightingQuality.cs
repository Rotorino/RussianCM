namespace Content.Client.CMU14.Lighting.Configuration;

/// <summary>Independent, bounded budgets; a preset change recreates viewport caches once.</summary>
public readonly record struct CinematicLightingQuality(
    int Level,
    int Sources,
    int AtmosphericSources,
    int BloomLevels,
    int ResolutionDivisor,
    int CircleSegments,
    int LocalEdges)
{
    public bool Irradiance => Level >= 2;
    public bool SurfaceEffects => Level >= 3;

    public static CinematicLightingQuality For(int value) => Math.Clamp(value, 0, 4) switch
    {
        1 => new(1, 16, 0, 3, 4, 24, 96),
        2 => new(2, 24, 0, 3, 3, 32, 144),
        3 => new(3, 40, 6, 4, 2, 40, 192),
        4 => new(4, 64, 12, 5, 2, 64, 320),
        _ => default,
    };
}
