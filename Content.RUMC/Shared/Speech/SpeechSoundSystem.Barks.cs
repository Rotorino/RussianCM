using Content.Shared._RuMC14.Speech;
using Content.Shared.Random.Helpers;
using Robust.Shared.Audio;
using Robust.Shared.Player;
using Robust.Shared.Prototypes;
using Robust.Shared.Random;

namespace Content.Shared.Speech.EntitySystems;

public sealed partial class SpeechSoundSystem
{
    private static readonly ProtoId<SpeechSoundsPrototype> HumanMale = "CMUHumanMale";
    private static readonly ProtoId<SpeechSoundsPrototype> HumanFemale = "CMUHumanFemale";
    private static readonly ProtoId<SpeechSoundsPrototype> HullrotBarks = "RuMCHullrotBarks";

    private void PlaySpeechWithBarks(Entity<SpeechComponent> speaker, Filter listeners,
        ProtoId<SpeechSoundsPrototype> voice, SoundSpecifier? sound)
    {
        if (sound == null || listeners.Count == 0)
            return;

        if (voice == HumanMale || voice == HumanFemale)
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
                var pitch = sound.Params.Pitch;
                if (barks.Variation != original.Variation)
                {
                    var random = SharedRandomExtensions.PredictedRandom(_gameTiming, GetNetEntity(speaker));
                    pitch = (float) random.NextGaussian(1, barks.Variation);
                }

                var parameters = sound.Params.AddVolume(bark.Params.Volume)
                    .WithPitchScale(pitch * bark.Params.Pitch)
                    .AddVariation(bark.Params.Variation);
                _audio.PlayEntity(bark, barkListeners, speaker, listeners.Count == 0, parameters);
            }
        }

        if (listeners.Count > 0)
            _audio.PlayEntity(sound, listeners, speaker, true);
    }
}
