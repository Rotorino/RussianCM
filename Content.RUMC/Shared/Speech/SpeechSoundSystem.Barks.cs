using Content.Shared._RuMC14.Speech;
using Robust.Shared.Audio;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;

namespace Content.Shared.Speech.EntitySystems;

public sealed partial class SpeechSoundSystem
{
    private static readonly ProtoId<SpeechSoundsPrototype> HullrotBarks = "RuMCHullrotBarks";

    private void PlaySpeechWithBarks(Entity<SpeechComponent> speaker, Filter listeners,
        ProtoId<SpeechSoundsPrototype> voice, SoundSpecifier? sound)
    {
        if (sound == null || listeners.Count == 0)
            return;

        if (voice.Id is "CMUHumanMale" or "CMUHumanFemale")
        {
            Filter? barkListeners = null;
            foreach (var session in listeners.Recipients)
            {
                if (_netConfig.GetClientCVar(session.Channel, RuMCBarkCVars.HullrotBarks))
                    (barkListeners ??= Filter.Empty()).AddPlayer(session);
            }

            if (barkListeners != null)
            {
                listeners.RemovePlayers(barkListeners.Recipients);
                var original = ProtoMan.Index(voice);
                var barks = ProtoMan.Index(HullrotBarks);
                var bark = sound == original.AskSound ? barks.AskSound
                    : sound == original.ExclaimSound ? barks.ExclaimSound
                    : barks.SaySound;
                _audio.PlayEntity(bark, barkListeners, speaker, listeners.Count == 0, sound.Params);
            }
        }

        if (listeners.Count > 0)
            _audio.PlayEntity(sound, listeners, speaker, true);
    }
}
