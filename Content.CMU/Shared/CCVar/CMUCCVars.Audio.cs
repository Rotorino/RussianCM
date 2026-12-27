// ReSharper disable CheckNamespace

using Robust.Shared.Configuration;

namespace Content.Shared.CCVar;

public sealed partial class CCVars
{
    public static readonly CVarDef<bool> CMUGunGameMusic =
        CVarDef.Create("cmu.gun_game_music", false, CVar.CLIENTONLY | CVar.ARCHIVE);
    public static readonly CVarDef<bool> CMUGunGameShuffle =
        CVarDef.Create("cmu.gun_game_shuffle", true, CVar.CLIENTONLY | CVar.ARCHIVE);
    public static readonly CVarDef<float> CMUGunGameVolume =
        CVarDef.Create("cmu.gun_game_volume", 0.35f, CVar.CLIENTONLY | CVar.ARCHIVE);
    public static readonly CVarDef<string> CMUGunGamePlaylist =
        CVarDef.Create("cmu.gun_game_playlist", "*", CVar.CLIENTONLY | CVar.ARCHIVE);

    public static readonly CVarDef<string> CMURadioShortcuts =
        CVarDef.Create("cmu.radio_shortcuts", "", CVar.CLIENTONLY | CVar.ARCHIVE);

    /// <summary>
    /// How loud jukeboxes play for this client, as a gain multiplier.
    /// </summary>
    public static readonly CVarDef<float> CMUJukeboxVolume =
        CVarDef.Create("cmu.jukebox_volume", 1f, CVar.CLIENTONLY | CVar.ARCHIVE);

    /// <summary>
    /// Per-listener limit for concurrent copies of a transient combat audio file.
    /// Admission happens before creating an audio entity; zero suppresses these sounds.
    /// </summary>
    public static readonly CVarDef<int> CMUTransientAudioPerFile =
        CVarDef.Create("cmu.audio_transient_per_file", 16, CVar.REPLICATED);
}
