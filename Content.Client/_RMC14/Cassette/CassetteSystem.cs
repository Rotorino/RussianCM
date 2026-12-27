// RuMC edit Start: dynamic cassette uploads
using System.IO;
using System.Threading.Tasks;
using Content.Client._RuMC14.Cassette;
using Content.Shared._RuMC14.Cassette;
// RuMC edit End
using Content.Shared._RMC14.Cassette;
using Content.Shared._RMC14.CCVar;
using Content.Shared.GameTicking;
using Content.Shared.Inventory;
using Content.Shared.Popups; // RuMC edit
using Robust.Client.Audio;
using Robust.Client.Player;
using Robust.Client.ResourceManagement;
using Robust.Client.UserInterface;
using Robust.Shared.Audio;
using Robust.Shared.Audio.Components;
using Robust.Shared.Audio.Systems;
using Robust.Shared.Configuration;
// using Robust.Shared.Prototypes; // CMU14: cassette songs load on demand.
using Robust.Shared.Timing;
using Robust.Shared.Utility;

namespace Content.Client._RMC14.Cassette;

public sealed partial class CassetteSystem : SharedCassetteSystem
{
    [Dependency] private AudioSystem _audio = default!;
    [Dependency] private IAudioManager _audioManager = default!;
    // [Dependency] private IComponentFactory _compFactory = default!; // CMU14
    [Dependency] private IConfigurationManager _config = default!;
    [Dependency] private IFileDialogManager _dialogs = default!;
    [Dependency] private InventorySystem _inventory = default!;
    [Dependency] private IPlayerManager _player = default!;
    // [Dependency] private IPrototypeManager _prototype = default!; // CMU14
    [Dependency] private IResourceCache _resourceCache = default!;
    [Dependency] private IGameTiming _timing = default!;
    // RuMC edit Start
    [Dependency] private RuMCDynamicCassetteSystem _dynamicCassettes = default!;
    [Dependency] private SharedPopupSystem _popup = default!;
    // RuMC edit End

    private float _gain;
    private readonly Dictionary<AudioStream, string> _names = new();
    private bool _trackDialogOpen; // RuMC edit

    public override void Initialize()
    {
        base.Initialize();

        SubscribeNetworkEvent<RoundRestartCleanupEvent>(OnRoundRestartCleanup);
        SubscribeLocalEvent<CassettePlayerComponent, ComponentRemove>(OnPlayerRemoved); // CMU14

        Subs.CVar(_config, RMCCVars.VolumeGainCassettes, SetGain, true);
        _dynamicCassettes.UploadFinished += OnDynamicUploadFinished; // RuMC edit

        // CMU14 Begin: AudioSystem loads songs when played. Preloading every tape retains
        // the entire decoded music library in native audio buffers for the client's lifetime.
        /*
        try
        {
            foreach (var entity in _prototype.EnumeratePrototypes<EntityPrototype>())
            {
                if (!entity.TryComp(out CassetteTapeComponent? tape, _compFactory))
                    continue;

                foreach (var sound in tape.Songs)
                {
                    var path = _audio.GetAudioPath(_audio.ResolveSound(sound));
                    _resourceCache.TryGetResource(new ResPath(path), out AudioResource? _);
                }
            }
        }
        catch (Exception e)
        {
            Log.Error($"Error preloading cassette songs:\n{e}");
        }
        */
        // CMU14 End
    }

    // RuMC edit Start
    public override void Shutdown()
    {
        _dynamicCassettes.UploadFinished -= OnDynamicUploadFinished;
        base.Shutdown();
    }
    // RuMC edit End

    // CMU14: reconcile local audio after state application and prediction replay have finished.
    // Applying an intermediate rollback state directly would stop a freshly predicted track.
    public override void FrameUpdate(float frameTime)
    {
        base.FrameUpdate(frameTime);

        var players = EntityQueryEnumerator<CassettePlayerComponent>();
        while (players.MoveNext(out var uid, out var player))
        {
            if (player.CustomAudioStream == null)
                continue;

            if (player.State == AudioState.Stopped)
                StopCustomTrack((uid, player));
            else
                _audio.SetState(player.CustomAudioStream, player.State);
        }
    }

    private void OnPlayerRemoved(Entity<CassettePlayerComponent> ent, ref ComponentRemove args)
    {
        StopCustomTrack(ent);
    }

    private void StopCustomTrack(Entity<CassettePlayerComponent> player)
    {
        // This entity is client-owned. Authoritative removal must also clean it up during state application.
        if (player.Comp.CustomAudioStream is { } stream && IsClientSide(stream))
            QueueDel(stream);
        player.Comp.CustomAudioStream = null;
    }
    // CMU14 end

    private void OnRoundRestartCleanup(RoundRestartCleanupEvent ev)
    {
        _names.Clear();
    }

    private void SetGain(float gain)
    {
        _gain = gain;
        if (_player.LocalEntity is not { } ent)
            return;

        var slots = _inventory.GetSlotEnumerator(ent);
        while (slots.MoveNext(out var slot))
        {
            if (slot.ContainedEntity is not { } contained ||
                !TryComp(contained, out CassettePlayerComponent? player))
            {
                continue;
            }

            SetAudioGain(player.AudioStream);
            SetAudioGain(player.CustomAudioStream);
        }
    }

    protected override EntityUid? PlayCustomTrack(Entity<CassettePlayerComponent> player, Entity<CassetteTapeComponent> tape)
    {
        base.PlayCustomTrack(player, tape);
        if (tape.Comp.CustomTrack is not AudioStream stream)
            return null;

        if (!_timing.IsFirstTimePredicted)
            return null;

        if (!_names.TryGetValue(stream, out var name))
            return null;

        var audioParams = player.Comp.AudioParams.WithVolume(SharedAudioSystem.GainToVolume(_gain));
        return _audio.PlayEntity(stream, player, new ResolvedPathSpecifier(name), audioParams)?.Entity;
    }

    protected override async void ChooseCustomTrack(Entity<CassetteTapeComponent> tape)
    {
        // RuMC edit Start: server-backed custom cassette uploads
        try
        {
            if (!_timing.IsFirstTimePredicted || _trackDialogOpen)
                return;

            _trackDialogOpen = true;
            var filters = new FileDialogFilters(new FileDialogFilters.Group("ogg"));
            var (file, fileName) = await _dialogs.GetFileAndName(filters, FileAccess.Read);
            if (file == null)
                return;

            await using (file)
            {
                if (TryComp(tape, out RuMCDynamicCassetteComponent? dynamicCassette)) // RuMC edit
                {
                    await ChooseDynamicTrack(tape, dynamicCassette, file, fileName);
                    return;
                }

                var audio = _audioManager.LoadAudioOggVorbis(file);
                tape.Comp.CustomTrack = audio;

                var name = $"/Audio/_RMC14/_CustomCassetteUploads/upload_{_names.Count}.ogg";
                _resourceCache.CacheResource(name, new AudioResource(audio));
                _names[audio] = name;
            }
        }
        catch (Exception e)
        {
            ShowUploadPopup("rumc-cassette-upload-invalid-file"); // RuMC edit
            Log.Error($"Error choosing custom cassette track:\n{e}");
        }
        finally
        {
            _trackDialogOpen = false;
        }
    }

    private async Task ChooseDynamicTrack(Entity<CassetteTapeComponent> tape,
        RuMCDynamicCassetteComponent dynamicCassette, // RuMC edit
        Stream file,
        string? fileName)
    {
        if (dynamicCassette.Tracks.Count >= dynamicCassette.MaxTracks)
        {
            ShowUploadPopup("rumc-cassette-upload-cassette-full"); // RuMC edit
            return;
        }

        var trackData = await ReadBoundedTrack(file);
        if (trackData == null || !RuMCDynamicCassetteLimits.IsValidOggVorbis(trackData)) // RuMC edit
        {
            ShowUploadPopup("rumc-cassette-upload-invalid-file"); // RuMC edit
            return;
        }

        using (var validationStream = new MemoryStream(trackData, writable: false))
        using (var decodedTrack = _audioManager.LoadAudioOggVorbis(validationStream, fileName))
        {
            if (decodedTrack.Length > TimeSpan.FromSeconds(RuMCDynamicCassetteLimits.MaxDurationSeconds)) // RuMC edit
            {
                ShowUploadPopup("rumc-cassette-upload-invalid-file"); // RuMC edit
                return;
            }
        }

        var title = GetTrackTitle(fileName);
        if (!RuMCDynamicCassetteLimits.IsTitleValid(title)) // RuMC edit
            title = Loc.GetString("rumc-cassette-default-track-title", ("number", dynamicCassette.Tracks.Count + 1)); // RuMC edit

        if (!_dynamicCassettes.TryQueueUpload(tape, title, trackData))
        {
            ShowUploadPopup("rumc-cassette-upload-busy"); // RuMC edit
            return;
        }

        ShowUploadPopup("rumc-cassette-upload-started"); // RuMC edit
    }

    private static string GetTrackTitle(string? fileName)
    {
        if (string.IsNullOrWhiteSpace(fileName))
            return string.Empty;

        var separatorIndex = Math.Max(fileName.LastIndexOf('/'), fileName.LastIndexOf('\\'));
        var titleStart = separatorIndex + 1;
        var extensionIndex = fileName.LastIndexOf('.');
        var titleLength = extensionIndex > titleStart
            ? extensionIndex - titleStart
            : fileName.Length - titleStart;
        return fileName.Substring(titleStart, titleLength).Trim();
    }

    private static async Task<byte[]?> ReadBoundedTrack(Stream file)
    {
        if (file.CanSeek && file.Length > RuMCDynamicCassetteLimits.MaxTrackBytes) // RuMC edit
            return null;

        var buffer = new byte[RuMCDynamicCassetteLimits.MaxTrackBytes + 1]; // RuMC edit
        var bytesRead = 0;
        while (bytesRead < buffer.Length)
        {
            var read = await file.ReadAsync(buffer.AsMemory(bytesRead, buffer.Length - bytesRead));
            if (read == 0)
                break;
            bytesRead += read;
        }

        if (bytesRead == 0 || bytesRead > RuMCDynamicCassetteLimits.MaxTrackBytes) // RuMC edit
            return null;

        Array.Resize(ref buffer, bytesRead);
        return buffer;
    }

    private void OnDynamicUploadFinished(RuMCCassetteUploadStatus status, Guid _) // RuMC edit
    {
        var localization = status switch
        {
            RuMCCassetteUploadStatus.Success => "rumc-cassette-upload-success",
            RuMCCassetteUploadStatus.CassetteFull => "rumc-cassette-upload-cassette-full",
            RuMCCassetteUploadStatus.RoundStorageFull => "rumc-cassette-upload-round-full",
            RuMCCassetteUploadStatus.UserStorageFull => "rumc-cassette-upload-user-full",
            RuMCCassetteUploadStatus.RateLimited => "rumc-cassette-upload-rate-limited",
            RuMCCassetteUploadStatus.InvalidPermit => "rumc-cassette-upload-permit-expired",
            _ => "rumc-cassette-upload-failed",
        };
        ShowUploadPopup(localization);
    }

    private void ShowUploadPopup(string localization)
    {
        if (_player.LocalEntity is { } player)
            _popup.PopupEntity(Loc.GetString(localization), player, player);
    }
    // RuMC edit End

    private void SetAudioGain(EntityUid? audio)
    {
        if (!TryComp(audio, out AudioComponent? audioComp))
            return;

#pragma warning disable RA0002
        audioComp.Params = audioComp.Params with { Volume = SharedAudioSystem.GainToVolume(_gain) };
#pragma warning restore RA0002
    }
}
