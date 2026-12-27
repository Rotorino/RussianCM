using Robust.Shared.Map;

namespace Content.Server.NPC.Components;

public sealed partial class NPCSteeringComponent
{
    /// <summary>Also exercise the group's corridor follower in single-Lesser comparison trials.</summary>
    public bool PreviewCorridor;
    public bool ImmediateContactStep;
    public EntityCoordinates? CorridorAim;
    public EntityCoordinates? GroupProgressPosition;
    public TimeSpan GroupRetryAt;
    public int GroupRetries;
}
