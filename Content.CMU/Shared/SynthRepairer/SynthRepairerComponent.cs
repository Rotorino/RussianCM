

namespace Content.Shared.CMU14.SynthRepairer;

[RegisterComponent]
public sealed partial class SynthRepairerComponent : Component
{
}

[ByRefEvent]
public record struct CMULiveSynthResetEvent(EntityUid Target, bool Success = false);
