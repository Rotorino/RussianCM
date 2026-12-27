using Content.Shared._RuMC14.Cassette;
using Content.Shared.GameTicking;
using Robust.Shared.ContentPack;
using Robust.Shared.Network;
using Robust.Shared.Timing;

namespace Content.Client._RuMC14.Cassette;

public sealed class RuMCDynamicCassetteSystem : EntitySystem
{
    [Dependency] private readonly INetManager _net = default!;
    [Dependency] private readonly IResourceManager _resources = default!;
    [Dependency] private readonly IGameTiming _timing = default!;

    private readonly MemoryContentRoot _content = new();
    private readonly HashSet<Guid> _knownTracks = new();
    private PendingUpload? _pendingUpload;
    private PendingUpload? _uploadInFlight;

    public event Action<RuMCCassetteUploadStatus, Guid>? UploadFinished;

    public override void Initialize()
    {
        base.Initialize();

        _resources.AddRoot(RuMCDynamicCassetteLimits.ContentPrefix, _content);

        SubscribeNetworkEvent<RoundRestartCleanupEvent>(_ => ClearRoundData());
    }

    public override void FrameUpdate(float frameTime)
    {
        base.FrameUpdate(frameTime);
        if ((_pendingUpload is { } pending && pending.ExpiresAt < _timing.CurTime) ||
            (_uploadInFlight is { } inFlight && inFlight.ExpiresAt < _timing.CurTime))
        {
            _pendingUpload = null;
            _uploadInFlight = null;
            UploadFinished?.Invoke(RuMCCassetteUploadStatus.InvalidPermit, default);
        }
    }

    private void ConfirmTrackReady(Guid trackId)
    {
        _net.ClientSendMessage(new RuMCCassetteTrackReadyMsg { TrackId = trackId });
    }

    public bool TryQueueUpload(EntityUid cassette, string title, byte[] trackData)
    {
        if (_pendingUpload != null ||
            _uploadInFlight != null ||
            !RuMCDynamicCassetteLimits.IsTitleValid(title) ||
            !RuMCDynamicCassetteLimits.IsValidOggVorbis(trackData))
        {
            return false;
        }

        var networkCassette = GetNetEntity(cassette);
        _pendingUpload = new PendingUpload(networkCassette,
            title,
            trackData,
            _timing.CurTime + RuMCDynamicCassetteLimits.UploadPermitLifetime);
        _net.ClientSendMessage(new RuMCCassetteUploadPermitRequestMsg
        {
            Cassette = networkCassette,
        });
        return true;
    }

    internal void OnUploadPermit(RuMCCassetteUploadPermitMsg message)
    {
        if (_pendingUpload is not { } pending || pending.Cassette != message.Cassette)
            return;

        _pendingUpload = null;
        _uploadInFlight = pending with
        {
            ExpiresAt = _timing.CurTime + RuMCDynamicCassetteLimits.UploadPermitLifetime,
        };
        _net.ClientSendMessage(new RuMCCassetteUploadStartMsg
        {
            Permit = message.Permit,
            Title = pending.Title,
            TotalBytes = pending.TrackData.Length,
        });

        for (var offset = 0; offset < pending.TrackData.Length; offset += RuMCDynamicCassetteLimits.MaxUploadChunkBytes)
        {
            var length = Math.Min(RuMCDynamicCassetteLimits.MaxUploadChunkBytes, pending.TrackData.Length - offset);
            _net.ClientSendMessage(new RuMCCassetteUploadChunkMsg
            {
                Permit = message.Permit,
                Offset = offset,
                Data = pending.TrackData.AsSpan(offset, length).ToArray(),
            });
        }
    }

    internal void OnTrackData(RuMCCassetteTrackDataMsg message)
    {
        if (!RuMCDynamicCassetteLimits.IsValidOggVorbis(message.Data))
            return;

        _content.AddOrUpdateFile(RuMCDynamicCassetteLimits.RelativePath(message.TrackId), message.Data);
        RememberTrack(message.TrackId);
        ConfirmTrackReady(message.TrackId);
    }

    internal static RuMCCassetteTrackCacheMsg TrackCacheReply(
        IEntitySystemManager systems, RuMCCassetteTrackCacheRequestMsg request)
    {
        // A server can request the cache before the client starts entity systems.
        // The cache belongs to this session, so there are no tracks to advertise yet.
        var reply = new RuMCCassetteTrackCacheMsg { RequestId = request.RequestId };
        if (systems.TryGetEntitySystem<RuMCDynamicCassetteSystem>(out var cassette))
        {
            reply.TrackIds = new Guid[cassette._knownTracks.Count];
            cassette._knownTracks.CopyTo(reply.TrackIds);
        }
        return reply;
    }

    internal void OnUploadResult(RuMCCassetteUploadResultMsg message)
    {
        if (message.Status == RuMCCassetteUploadStatus.Success &&
            message.TrackId != Guid.Empty &&
            _uploadInFlight is { } upload)
        {
            _content.AddOrUpdateFile(RuMCDynamicCassetteLimits.RelativePath(message.TrackId), upload.TrackData);
            RememberTrack(message.TrackId);
            ConfirmTrackReady(message.TrackId);
        }

        _pendingUpload = null;
        _uploadInFlight = null;
        UploadFinished?.Invoke(message.Status, message.TrackId);
    }

    private void ClearRoundData()
    {
        _content.Clear();
        _knownTracks.Clear();
        _pendingUpload = null;
        _uploadInFlight = null;
    }

    private void RememberTrack(Guid trackId)
    {
        if (_knownTracks.Contains(trackId))
            return;

        if (_knownTracks.Count >= RuMCDynamicCassetteLimits.MaxTracksPerRound)
        {
            var forgottenTrack = Guid.Empty;
            foreach (var knownTrack in _knownTracks)
            {
                forgottenTrack = knownTrack;
                break;
            }

            _knownTracks.Remove(forgottenTrack);
        }

        _knownTracks.Add(trackId);
    }

    private sealed record PendingUpload(NetEntity Cassette, string Title, byte[] TrackData, TimeSpan ExpiresAt);
}
