using System.Numerics;
using Robust.Shared.Map;

namespace Content.Server.CMU14.Xenomorphs.Runner;

[RegisterComponent]
public sealed partial class CMURunnerCombatComponent : Component
{
    [DataField] public Robust.Shared.Prototypes.EntProtoId LeapAction = "ActionXenoLeap";
    [DataField] public float ShortPassDamage = 45f;
    [DataField] public TimeSpan BreakContactTime = TimeSpan.FromSeconds(1.5);
    public EntityUid? Target;
    public EntityUid? SupportingMarine;
    public bool StartedFrenzy;
    public TimeSpan NextFrenzy;
    public EntityUid? TackleTarget;
    public EntityUid? DownedMarine;
    public TimeSpan HoldCornerUntil;
    public TimeSpan TackleUntil;
    public EntityCoordinates? ScreenedExit;
    public TimeSpan NextScreenedExit, ScreenedExitDeadline;
    public MapCoordinates SupportPosition;
    public TimeSpan SupportSeenUntil, NextSupportScan, RegroupUntil;
    public RunnerDecision Decision = RunnerDecision.Assessing;
    public readonly Dictionary<string, int> AbilityUses = new();
    public int DamageEvents;
    public readonly List<(TimeSpan Time, float Damage)> IncomingHits = new();
    public readonly Dictionary<EntityUid, List<(TimeSpan Time, float Damage)>> IncomingByMarine = new();
    public readonly Dictionary<EntityUid, List<(TimeSpan Time, float Damage)>> OutgoingHits = new();
    public (EntityUid Target, TimeSpan Time, float Damage)? LastClaw;
    public TimeSpan NextExitAttackCheck;
    public TimeSpan NextPositionReview;
    public TimeSpan NextShelterCheck;
    public TimeSpan ClosePassUntil;
    public Vector2 LastSidestep;
    public readonly Queue<(TimeSpan Time, MapCoordinates Point)> RecentMovement = new();
    public EntityCoordinates? CombatPosition;
    public EntityCoordinates? FightingCorner;
    public RunnerAmbush? Ambush;
    public TimeSpan NextAmbush;
    public TimeSpan CornerReview, CornerDeadline;
    public int DamageAtCorner;
    public bool BrokePair;
    public bool Disengaging;
    public bool RestingInCover;
    public MapCoordinates? LastExposed;
    public EntityCoordinates? Refuge;
    public EntityCoordinates? TunnelExit;
    public TimeSpan NextDig;
    public bool UnderPressure;
    public string PlanReason = "";
    public ExchangeDecision Exchange;
    public float IncomingDps;
    public float SurvivalSeconds;
    public float FinishSeconds;
    public int LandedSlashes;
    public int PassHits;
    public bool Slashing;
    public bool TookHit;
    public TimeSpan NextThink;
    public TimeSpan ReassessAt;
    public TimeSpan AdjustmentDeadline;
    public TimeSpan NextAdjustment;
    public TimeSpan NextExitStep;
    public EntityCoordinates? EscapePoint;
    public EntityCoordinates? PreviousRetreat;
    public readonly Queue<EntityCoordinates> DodgePoints = new();
    public bool DestinationHasCover;
    public readonly Queue<EntityCoordinates> FlankRoute = new();
    public EntityCoordinates? FlankDestination;
    public TimeSpan? ExposedSince;
    public EntityCoordinates LastLeapOrigin;
    public TimeSpan LeapStartedAt;
    public readonly List<(MapCoordinates Launch, MapCoordinates Threat, Vector2 Bearing, TimeSpan Until)> RejectedFlanks = new();
    public bool AdjustedFlank;
    public float BestWaypointDistance;
    public TimeSpan ProgressDeadline;
    public TimeSpan NextDirectApproach;
    public TimeSpan RetreatUntil;
    public MapCoordinates RetreatProgress;
    public EntityCoordinates? SearchOrigin;
    public EntityCoordinates? SearchGoal;
    public readonly Queue<EntityCoordinates> Searched = new();
    public TimeSpan PursuitUntil;
    public TimeSpan PursuitAtDeparture;
    public float ClosingTravel;
    public Vector2 ChaseHeading;
    public TimeSpan CounterWindowUntil;
    public TimeSpan CounterDeadline;
    public TimeSpan NextCounter;
    public int CounterSlashes;
    public int RetreatSlashes;
    public EntityCoordinates? VacatedCover;
    public TimeSpan AvoidCoverUntil;
    public TimeSpan HoldAfterFailedPassUntil;
    public Vector2 LastSeenFacing;
    public Vector2 LastAttackBearing;
    public Vector2 PreviousAttackBearing;
    public Vector2 PassBearing;
    public bool NeedsNewApproach;
    public EntityCoordinates? LastSeen;
    public TimeSpan SeenAt;
}

public enum AmbushPhase : byte
{
    BreakSight,
    CrossEntrance,
    DrawPursuit,
    Intercept,
    WatchEntrance,
}

public enum RunnerTactic : byte { DrawPair, Intercept, Pursue, Skirmish, BreakContact, Pin, QuickPass, Duel, DriveBy, Relocate, Reassess, Bait }

public sealed class RunnerPass(EntityCoordinates exit, Vector2 heading, TimeSpan now)
{
    public EntityCoordinates Exit = exit;
    public EntityCoordinates? Crossing;
    public EntityCoordinates? PreviousExit;
    public EntityCoordinates? ProbeOrigin;
    public readonly Vector2 Heading = heading;
    public readonly TimeSpan Started = now;
    public TimeSpan Review, MoveUntil;
    public TimeSpan? ShelteredSince;
    public TimeSpan NextReturnCheck;
    public bool CounterPass;
    public bool Cleared;
    public EntityUid? StrikeTarget;
    public MapCoordinates Contact;
}

public sealed class RunnerSighting(EntityUid marine, MapCoordinates position, TimeSpan now)
{
    public readonly EntityUid Marine = marine;
    public MapCoordinates Previous = position;
    public MapCoordinates Position = position;
    public Vector2 Velocity;
    public TimeSpan Sample = now;
    public TimeSpan Seen = now;
    public bool Tracked;
}

public sealed class RunnerAmbush(EntityCoordinates corner, EntityCoordinates entrance, EntityCoordinates pocket,
    TimeSpan start)
{
    public RunnerSighting? Lead, Partner;
    public RunnerPass? Pass;
    public readonly TimeSpan Started = start;
    public RunnerTactic Tactic;
    public EntityCoordinates? Approach;
    public EntityCoordinates? FightPoint = pocket;
    public TimeSpan NextReview, Commitment, OpportunityUntil, PassStarted;
    public int Changes;
    public EntityCoordinates? ReturnPoint;
    public TimeSpan Review;
    public bool ShortPasses;
    public bool FreeFight;
    public readonly EntityCoordinates Corner = corner;
    public readonly EntityCoordinates Entrance = entrance;
    public readonly EntityCoordinates Pocket = pocket;
    public AmbushPhase Phase;
    public TimeSpan Deadline = start + TimeSpan.FromSeconds(12);
    public EntityUid? Pulled;
    public EntityUid? Pinned;
    public EntityUid? Interrupted;
    public bool Second;
    public EntityCoordinates? Destination => Pass?.Crossing ?? Pass?.Exit ?? ReturnPoint ?? Approach ?? Phase switch
    {
        AmbushPhase.BreakSight => Corner,
        AmbushPhase.CrossEntrance => Entrance,
        AmbushPhase.DrawPursuit => Pocket,
        AmbushPhase.Intercept when Pulled != null => Pocket,
        _ => null,
    };
}

public enum ExchangeDecision { Assessing, Continue, Finish, Withdraw }

public enum RunnerDecision
{
    Burrowing, Tunneling,
    ReturningToCorner,
    Searching, Closing, Flanking, Leaping, Pressing, EvadingTurn, EvadingHit, EndingBurst, Recovering, HoldingCover, SeekingCover, AdjustingCover, WaitingForOpening, BreakingPursuit, Countering, LettingMarinePass, TakingOpening,
    ClosingForRetreatPounce, ClosingForFlankPounce, RetreatPounce, ClosingToStrike, Investigating, UsingCasteAbility, RepositioningAfterShot, Preparing, FollowingUp, HoldingFiringLane, DefendingWeeds, Bracing, ReloadingBehindCover, Peeking, AmbushingCorner, MovingBehindCover,
    Assessing,
    FinishingTogether, WaitingForBackup, AdvancingTogether, PushingWeeds,
    ReturningToWeeds, HealingOnWeeds, Screening, PlantingWeeds, BuildingCover, CoveringWithdrawal,
}
