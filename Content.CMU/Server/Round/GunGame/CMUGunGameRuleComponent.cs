using Content.Shared.CMU14.Round.GunGame;
using Robust.Shared.Map;
using Robust.Shared.Prototypes;

namespace Content.Server.CMU14.Round.GunGame;

[RegisterComponent]
public sealed partial class CMUGunGameRuleComponent : Component
{
    [DataField(required: true)] public List<CMUGunGameStage> Pistols = new();
    [DataField(required: true)] public List<CMUGunGameStage> Weapons = new();
    [DataField(required: true)] public List<CMUGunGameStage> Threats = new();
    [DataField(required: true)] public List<CMUGunGameStage> Xenos = new();
    public List<CMUGunGameStage> Stages = new();
    [DataField] public int Radius = 32;
    [DataField] public int SpawnOffset = 6;
    [DataField] public int SpawnSpacing = 6;
    [DataField] public TimeSpan MoveInterval = TimeSpan.FromSeconds(90);
    [DataField] public TimeSpan MoveWarning = TimeSpan.FromSeconds(30);

    // Minds persist across changes of body and disconnects.
    public readonly Dictionary<EntityUid, CMUGunGamePlayer> Players = new();
    public readonly List<EntityCoordinates> Anchors = new();
    // One list per tile of depth, starting at the preferred radius.
    public List<EntityCoordinates>[] Spawns = [];
    public TimeSpan RetrySpawnAt;
    public EntityCoordinates Center;
    public EntityCoordinates PreviousCenter;
    public string Leader = string.Empty;
    public int LeaderLevel = 1;
    public TimeSpan NextMove;
    public TimeSpan NextRadarScan;
    public TimeSpan? RelocateAt;
    public string? Winner;
}

[DataDefinition]
public sealed partial class CMUGunGameStage
{
    [DataField(required: true)] public EntProtoId Body;
    [DataField] public EntProtoId? Weapon;
    [DataField] public EntProtoId? Magazine;
    [DataField] public LocId? Label;
}

public sealed class CMUGunGamePlayer(EntityUid mind, string name, CMUGunGameLook look)
{
    public readonly CMUGunGameLook Look = look;
    public readonly EntityUid Mind = mind;
    public readonly string Name = name;
    public EntityUid Body;
    public EntityUid? Weapon;
    public int Stage;
    public bool Respawning;
    public bool Advancing;
    public bool Relocating;
    public TimeSpan RadarVisibleAt;
}

[RegisterComponent]
public sealed partial class CMUGunGameFighterComponent : Component
{
    public EntityUid Rule;
    public EntityUid Mind;
    public EntityUid? GraceAttacker;
    public TimeSpan GraceEndsAt;
}
