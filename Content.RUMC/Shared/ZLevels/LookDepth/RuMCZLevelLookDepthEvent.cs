using Robust.Shared.Serialization;

namespace Content.Shared._RuMC14.ZLevels.LookDepth;

[Serializable, NetSerializable]
public sealed class RuMCZLevelLookDepthEvent : EntityEventArgs
{
    public readonly bool Up;

    public RuMCZLevelLookDepthEvent(bool up)
    {
        Up = up;
    }
}

/// <summary>
/// Raised on the viewer when the levels it looks at change.
/// </summary>
[ByRefEvent]
public record struct RuMCZLevelLookDepthChangedEvent;
