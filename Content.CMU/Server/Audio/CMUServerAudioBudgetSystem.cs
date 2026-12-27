using Content.Shared.CMU14.Audio;
using Robust.Shared.Audio.Components;

namespace Content.Server.CMU14.Audio;

public sealed partial class CMUServerAudioBudgetSystem : CMUSharedAudioBudgetSystem
{
    public override void Initialize()
    {
        base.Initialize();

        // Only the server tracks listener slots. TTS owns this event on the client.
        // Release the slot on removal, when the source can no longer be restarted.
        SubscribeLocalEvent<AudioComponent, ComponentRemove>(OnAudioEnded);
    }
}
