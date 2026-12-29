using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Threats.Mobs.WorkingJoe;

[Serializable, NetSerializable]
public sealed class WorkingJoeVoiceLine
{
    public string Category = string.Empty;
    public string DisplayName = string.Empty;
    public string EmoteId = string.Empty;
    // RuMC edit start: the menu can have two recordings of one emote.
    public bool English;
    public string RecordingId = string.Empty;
    // RuMC edit end
}
