using Content.Shared.Corvax.TTS;
using Content.Shared.Corvax.CCCVars;
using Robust.Client.Audio;
using Robust.Client;
using Robust.Shared.Network;
using System.IO;
using Robust.Shared.Audio;
using Robust.Shared.Audio.Systems;
using Robust.Shared.Configuration;
using Content.Shared.Chat;
using System.Linq;
using Robust.Shared.Audio.Components;
using Content.Shared.GameTicking;
using Robust.Shared.Timing;

namespace Content.Client.Corvax.TTS;

// RuCM TTS
// CMU14 class: TTS voice selection, ordered delivery and playback.
public sealed partial class TTSSystem : EntitySystem
{
    [Dependency] private readonly IAudioManager _audioManager = default!;
    [Dependency] private readonly AudioSystem _audio = default!;
    [Dependency] private readonly IBaseClient _client = default!;
    [Dependency] private readonly IClientNetManager _net = default!;
    [Dependency] private readonly IConfigurationManager _cfg = default!;
    [Dependency] private readonly IGameTiming _timing = default!;

    // CMU14 Begin - avoid static span literals rejected by the client IL verifier.
    private static readonly byte[] OggSignature = System.Text.Encoding.ASCII.GetBytes("OggS");
    private static readonly byte[] RiffSignature = System.Text.Encoding.ASCII.GetBytes("RIFF");
    private static readonly byte[] WaveSignature = System.Text.Encoding.ASCII.GetBytes("WAVE");
    // CMU14 End

    private readonly Dictionary<EntityUid, PlayingSound> _playing = new();
    // Stop queues deletion. Keep the WAV alive until AudioSystem has disposed the source
    // in ComponentShutdown, even if the lane has already started another clip.
    private readonly Dictionary<EntityUid, AudioStream> _streams = new();
    private readonly Dictionary<PlaybackLane, EntityUid> _activeLanes = new();
    private readonly List<EntityUid> _finished = new();
    private readonly List<PlaybackLane> _queuedLanes = new();
    private CMUTTSPlaybackQueue<PlaybackLane, PlayTTSEvent> _queue = default!;

    private enum PlaybackChannel : byte { Local, Radio, Announcement, Preview }
    private readonly record struct PlaybackLane(NetEntity? Speaker, PlaybackChannel Channel);
    private sealed record PlayingSound(bool Whisper, PlaybackLane Lane, uint PlaybackId, NetEntity? Source);

    public override void Initialize()
    {
        base.Initialize();
        _queue = new CMUTTSPlaybackQueue<PlaybackLane, PlayTTSEvent>(() => _timing.RealTime);

        SubscribeLocalEvent<AudioComponent, ComponentRemove>(OnAudioRemoved);
        SubscribeNetworkEvent<PlayTTSEvent>(OnPlayTTS);
        SubscribeNetworkEvent<AddReferenceVoiceResponse>(OnReferenceVoiceResult);
        SubscribeNetworkEvent<ReferenceVoiceCatalogResponse>(OnReferenceVoiceCatalog);
        SubscribeNetworkEvent<ReferenceVoiceAccessResponse>(OnReferenceVoiceAccess);
        SubscribeNetworkEvent<DeleteReferenceVoiceResponse>(OnReferenceVoiceDeleteResult);
        SubscribeNetworkEvent<RoundRestartCleanupEvent>(_ => StopTTS());
        _client.RunLevelChanged += OnRunLevelChanged;
        _cfg.OnValueChanged(CCCVars.TTSVolume, OnVolumeChanged);
        _cfg.OnValueChanged(CCCVars.TTSEnabled, OnEnabledChanged);
    }

    public override void Shutdown()
    {
        _client.RunLevelChanged -= OnRunLevelChanged;
        _cfg.UnsubValueChanged(CCCVars.TTSVolume, OnVolumeChanged);
        _cfg.UnsubValueChanged(CCCVars.TTSEnabled, OnEnabledChanged);
        StopTTS();
        base.Shutdown();
    }

    public override void FrameUpdate(float frameTime)
    {
        base.FrameUpdate(frameTime);

        _finished.Clear();
        foreach (var (uid, _) in _playing)
        {
            if (TryComp<AudioComponent>(uid, out var audio) &&
                audio.State != AudioState.Stopped && (!audio.Started || audio.Playing))
                continue;
            _finished.Add(uid);
        }
        foreach (var uid in _finished)
            FinishPlayback(uid, true);
        _queue.CopyKeys(_queuedLanes);
        foreach (var lane in _queuedLanes)
            StartQueuedPlayback(lane);
    }

    private void StopTTS()
    {
        foreach (var uid in _playing.Keys.ToArray())
            FinishPlayback(uid, false);
        _queue.Clear();
        _activeLanes.Clear();

        CleanupRadioEffect();
    }

    private void OnRunLevelChanged(object? sender, RunLevelChangedEventArgs args)
    {
        if (args.NewLevel == ClientRunLevel.Initialize)
            StopTTS();
    }

    private void OnEnabledChanged(bool enabled)
    {
        if (!enabled)
            StopTTS();
    }

    private void FinishPlayback(EntityUid uid, bool played)
    {
        if (!_playing.Remove(uid, out var sound))
            return;
        _audio.Stop(uid);
        _activeLanes.Remove(sound.Lane);
        if (sound.PlaybackId != 0 && _net.IsConnected)
            RaiseNetworkEvent(new TTSPlaybackFinishedEvent(sound.PlaybackId, sound.Source, played));
    }

    private void OnAudioRemoved(EntityUid uid, AudioComponent component, ComponentRemove args)
    {
        if (_streams.Remove(uid, out var stream))
            stream.Dispose();
    }

    private void OnVolumeChanged(float volume)
    {
        if (!float.IsFinite(volume) || volume <= 0)
        {
            StopTTS();
            return;
        }
        foreach (var (uid, sound) in _playing)
            _audio.SetVolume(uid, SharedAudioSystem.GainToVolume(Math.Clamp(volume, 0f, 1f)) - (sound.Whisper ? 6f : 0f));
    }

    public void RequestPreviewTTS(string voiceId)
    {
        RaiseNetworkEvent(new RequestPreviewTTSEvent(voiceId));
    }

    private void OnPlayTTS(PlayTTSEvent ev)
    {
        var volume = _cfg.GetCVar(CCCVars.TTSVolume);
        if (!_cfg.GetCVar(CCCVars.TTSEnabled) || !float.IsFinite(volume) || volume <= 0f ||
            ev.Data.Length is < 12 or > 8388608)
            return;

        // Remote radios share a lane; local speech remains independent for each speaker.
        var channel = ev.IsAnnouncement ? PlaybackChannel.Announcement : ev.IsRadio ? PlaybackChannel.Radio :
            ev.SpeakerUid == null ? PlaybackChannel.Preview : PlaybackChannel.Local;
        var lane = new PlaybackLane(channel == PlaybackChannel.Local ? ev.SpeakerUid : null, channel);
        if (channel == PlaybackChannel.Preview)
        {
            _queue.Clear(lane);
            if (_activeLanes.TryGetValue(lane, out var previous))
                FinishPlayback(previous, false);
        }
        if (_queue.Enqueue(lane, ev, ev.Data.Length))
            StartQueuedPlayback(lane);
    }

    private void StartQueuedPlayback(PlaybackLane lane)
    {
        if (_activeLanes.ContainsKey(lane) || _playing.Count >= 32)
            return;
        while (_queue.TryDequeue(lane, out var ev))
        {
            if (PlayTTS(ev, lane))
                return;
        }
    }

    private bool PlayTTS(PlayTTSEvent ev, PlaybackLane lane)
    {
        var volume = _cfg.GetCVar(CCCVars.TTSVolume);
        if (!_cfg.GetCVar(CCCVars.TTSEnabled) || !float.IsFinite(volume) || volume <= 0f)
            return false;

        volume = Math.Clamp(volume, 0f, 1f);
        EntityUid? source = null;
        // Resolve spatial sources before WAV decoding and audio-buffer allocation.
        if (ev.SourceUid is { } netSource && !ev.IsRadio &&
            (!TryGetEntity(netSource, out source) || TerminatingOrDeleted(source)))
            return false;

        AudioStream? stream = null;

        try
        {
            using var data = new MemoryStream(ev.Data, writable: false);
            if (ev.Data.AsSpan(0, 4).SequenceEqual(OggSignature))
                stream = _audioManager.LoadAudioOggVorbis(data);
            else if (ev.Data.AsSpan(0, 4).SequenceEqual(RiffSignature) && ev.Data.AsSpan(8, 4).SequenceEqual(WaveSignature))
                stream = _audioManager.LoadAudioWav(data);
            else
                return false;

            var audioParams = AudioParams.Default
                .WithVolume(SharedAudioSystem.GainToVolume(volume) - (ev.IsWhisper ? 6f : 0f))
                .WithMaxDistance(ev.IsWhisper ? SharedChatSystem.WhisperMuffledRange : SharedChatSystem.VoiceRange);

            if (source is { } sourceUid)
            {
                var playback = _audio.PlayEntity(
                    stream,
                    sourceUid,
                    null,
                    audioParams);

                if (playback is { } played)
                {
                    TrackPlayback(played.Entity, stream, ev, lane);
                    stream = null;
                    return true;
                }

                return false;
            }

            var globalPlayback = _audio.PlayGlobal(
                stream,
                null,
                ev.IsRadio
                    ? audioParams.WithPitchScale(0.99f)
                    : audioParams);

            if (globalPlayback is { } global)
            {
                TrackPlayback(global.Entity, stream, ev, lane);
                stream = null;
                if (ev.IsRadio)
                    ApplyRadioEffect(global);

                return true;
            }
        }
        catch (Exception e)
        {
            Logger.Warning($"Could not play TTS audio: {e.Message}");
        }
        finally
        {
            stream?.Dispose();
        }
        return false;
    }

    private void TrackPlayback(EntityUid uid, AudioStream stream, PlayTTSEvent ev, PlaybackLane lane)
    {
        _streams.Add(uid, stream);
        _playing.Add(uid, new PlayingSound(ev.IsWhisper, lane, ev.PlaybackId, ev.SourceUid));
        _activeLanes.Add(lane, uid);
    }
}
