using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Packs;

[RegisterComponent]
public sealed partial class CMUPackTerrainComponent : Component
{
    public Vector2i Start, End;
    public readonly List<Vector2i> Trail = new();
    public readonly HashSet<Vector2i> Ground = new();
    public readonly List<ResinDistrict> Districts = new();
    public readonly List<ResinDistrict> LineCrew = new();
    public readonly List<ResinModule> Modules = new();
    public readonly Dictionary<Vector2i,(Vector2i Start,Vector2i End)> LinkEnds = new();
    // A planned route may cross an openable door or a breakable barricade.
    // These are independent of the hive's own construction inventory.
    public readonly Dictionary<Vector2i, EntityUid> Passages = new();
    public readonly Dictionary<Vector2i, TimeSpan> DeniedUntil = new();
    public readonly Dictionary<Vector2i, (EntityUid Barricade, TimeSpan Review)> Breakthroughs = new();
    public readonly Dictionary<Vector2i,EntityUid> Gates = new();
    public readonly HashSet<Vector2i> Built = new();
    public readonly HashSet<Vector2i> SolidResin = new();
    public readonly HashSet<Vector2i> Planned = new();
    public readonly HashSet<Vector2i> Exclusion = new();
    public readonly Dictionary<Vector2i,TimeSpan> Retry = new();
    public readonly HashSet<Vector2i> NoResin = new();
    // Rotate the probe within each patch so a single surviving weed can't hide a cleared room.
    public readonly List<Vector2i[]> WeedPatches = new();
    public readonly Dictionary<Vector2i, TimeSpan> WeedRetry = new();
    public int WeedProbe;
    public TimeSpan NextWeedSurvey;
    public TimeSpan NextCrew;
    public TimeSpan NextExpansion;
    public Vector2i? LastFront;
    public string? PreferredLayout;
    public readonly HashSet<Vector2i> Lava = new();
    public readonly HashSet<Vector2i> CavernWalls = new();
}

[RegisterComponent]
public sealed partial class CMUXenoMarchComponent : Component
{
    public string Caste = string.Empty;
    public int Pack;
    public bool Wing, Builder, Exact;
    public Vector2i? Work;
    public Vector2i Facing;
    public List<Vector2i> Route = new();
    public int Cursor;
    public EntityCoordinates? RallyCenter, RallyPost;
    public TimeSpan Check, NextSeed;
    public int District;
    public ResinSite? Site;
    public ResinModule? Module;
    public Vector2i? Panel;
    public TimeSpan ReviewModule;
    public bool Frontline;
    public Vector2i AnchorTile;
    public TimeSpan AnchorSince, DetourUntil;
    public int Recoveries;
    public List<Vector2i> Detour = new();
    public TimeSpan Arrived, LastProgress, NextRoute;
    public float BestDistance;
    public string Job = string.Empty;
}

public sealed class ResinDistrict(Vector2i center)
{
    public readonly Vector2i Center = center;
    public readonly List<ResinSite> Sites = new();
    public EntityUid Worker;
    public TimeSpan ReplaceAfter;
}

public sealed class ResinSite(Vector2i tile, Vector2i facing, string purpose)
{
    public readonly Vector2i Tile = tile;
    public readonly Vector2i Facing = facing;
    public readonly string Purpose = purpose;
    public TimeSpan Review;
    public bool Fortify => Purpose != "Spread";
}

public sealed class ResinModule(string design, string piece, Vector2i center, List<Vector2i> tiles)
{
    public readonly string Design = design;
    public TimeSpan? AddedAt;
    public bool JoinsSites;
    public bool IsDoor => Piece is "Gate" or "WallGate";
    // From the face of a completed post to natural rock or a building wall.
    public (Vector2i Post, Vector2i Wall)? WallSpan;
    public readonly string Piece = piece;
    public readonly Vector2i Center = center;
    public readonly List<Vector2i> Tiles = tiles;
}
