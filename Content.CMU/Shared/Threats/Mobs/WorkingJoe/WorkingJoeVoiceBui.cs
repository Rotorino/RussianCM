using Robust.Shared.Serialization;

namespace Content.Shared.CMU14.Threats.Mobs.WorkingJoe;

[Serializable, NetSerializable]
public enum WorkingJoeVoiceUiKey : byte
{
    Key
}

[Serializable, NetSerializable]
public sealed class WorkingJoePlayLineMessage : BoundUserInterfaceMessage
{
    public string EmoteId;

    // RuMC edit start: the selected row determines the language, including in favorites.
    public bool English;

    public WorkingJoePlayLineMessage(string emoteId, bool english = false)
    {
        EmoteId = emoteId;
        English = english;
    }
    // RuMC edit end
}
