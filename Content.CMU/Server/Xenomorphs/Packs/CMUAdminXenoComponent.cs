using Content.Shared.CMU14.Expeditions;

namespace Content.Server.CMU14.Xenomorphs.Packs;

// Pack identity survives the loss of any member, including the first spawn.
[RegisterComponent]
public sealed partial class CMUAdminXenoComponent : Component
{
    public AdminXenoPack Pack = default!;
    public bool Arrived;
    public int Wing;
    public Vector2i? PatrolGoal;
    public TimeSpan NextPatrol;
    public TimeSpan NextRecoveryCheck;
}

public sealed class AdminXenoPack(int number, EntityUid grid, EntityUid hive)
{
    public readonly int Number = number;
    public readonly EntityUid Grid = grid;
    public readonly EntityUid Hive = hive;
    public CMUXenoOrder Order = CMUXenoOrder.Release;
    public Vector2i Goal;
    public CMUPackTerrainComponent? Site;
    public TimeSpan NextSurvey;
    public AdminXenoZone? Zone;
    public CMUPackTerrainComponent? AssaultTerrain;
    public CMUPackTerrainComponent? Construction => Site ?? Zone?.Construction;
    public Vector2i BuildCenter => Site == null && Zone != null ? Zone.Center : Goal;
}

// Independent of the current movement order. Only actual friendly nodes can
// be used for recovery. A zone without builders is still a valid rally area.
public sealed class AdminXenoZone(Vector2i center, int radius, string layout, CMUPackTerrainComponent survey, bool build)
{
    public readonly Vector2i Center = center;
    public readonly int Radius = radius;
    public readonly string Layout = layout;
    public readonly CMUPackTerrainComponent Survey = survey;
    public readonly CMUPackTerrainComponent? Construction = build ? survey : null;
    public readonly List<EntityUid> Sources = new();
    public readonly List<Vector2i> Posts = new();
    public bool Patrol;
}
