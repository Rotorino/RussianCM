using System.Numerics;
using Robust.Shared.GameStates;
using Robust.Shared.Map;
using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Round.GunGame;

/// <summary>Server-issued stage and destination for the local combatant's HUD.</summary>
[RegisterComponent, NetworkedComponent, AutoGenerateComponentState]
public sealed partial class CMUGunGameComponent : Component
{
    public override bool SendOnlyToOwner => true;
    [AutoNetworkedField] public int Level;
    [AutoNetworkedField] public int Total;
    [AutoNetworkedField] public string Stage = string.Empty;
    [AutoNetworkedField] public MapCoordinates Center;
    [AutoNetworkedField] public Vector2 PreviousCenter;
    [AutoNetworkedField] public Vector2 GridCenter;
    [AutoNetworkedField] public Vector2 PreviousGridCenter;
    [AutoNetworkedField] public float Radius;
    [AutoNetworkedField] public TimeSpan? RelocateAt;
    [AutoNetworkedField] public TimeSpan MoveDuration;
    [AutoNetworkedField] public string Leader = string.Empty;
    [AutoNetworkedField] public int LeaderLevel;
}

// Keep frequent radar updates separate from the stage and arena state.
[RegisterComponent, NetworkedComponent, AutoGenerateComponentState]
public sealed partial class CMUGunGameRadarComponent : Component
{
    public override bool SendOnlyToOwner => true;
    public const float Range = 20;
    [AutoNetworkedField] public Vector2[] Contacts = [];
}

[Serializable, NetSerializable]
public sealed class CMUGunGameAdvanceEvent(string player, int level, string stage) : EntityEventArgs
{
    public readonly string Player = player;
    public readonly int Level = level;
    public readonly string Stage = stage;
}
