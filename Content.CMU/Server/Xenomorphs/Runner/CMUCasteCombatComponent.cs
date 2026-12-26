using Robust.Shared.Map;
using Robust.Shared.Prototypes;

namespace Content.Server.CMU14.Xenomorphs.Runner;

[RegisterComponent]
public sealed partial class CMUCasteCombatComponent : Component
{
    // Each distance is a tactical use limit. The native action still validates its target and cost.
    [DataField] public Dictionary<EntProtoId, float> Attacks = new();
    [DataField] public bool PressMelee;
    [DataField] public float FiringDistance;
    [DataField] public CasteStance Stance;
    [DataField] public EntProtoId? Preparation;
    [DataField] public EntProtoId? Opener;
    [DataField] public EntProtoId? FollowUp;
    [DataField] public EntProtoId? HomeAction;
    public TimeSpan NextHomeAction;
    public bool StartedResinWalker;
    public EntityUid? SequenceTarget;
    public TimeSpan SequenceUntil;
    public TimeSpan NextPreparation;
    public TimeSpan FiringUntil;
    public EntityCoordinates? ReloadCover, PeekPoint;
    public TimeSpan CoverDeadline, PeekAfter, NextCoverSearch;
    public TimeSpan HoldUntil;
    public EntityUid? MineTarget;
    public EntityCoordinates? SnarePoint;
    public TimeSpan BlastAt;
    public EntityCoordinates? WeedAnchor;
    public TimeSpan NextAbility;
}

public enum CasteStance
{
    Skirmish, DefendWeeds, Brawl, Guard, Charge, FireAndMove, Artillery
}
