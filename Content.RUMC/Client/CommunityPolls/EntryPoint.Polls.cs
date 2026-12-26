using Content.Client.RUMC.CommunityPolls;
using Content.Shared._RuCM.CommunityPolls;
using Robust.Shared.Network;

namespace Content.Client.Entry;

public sealed partial class EntryPoint
{
    [Dependency] private readonly INetManager _pollNet = default!;

    private void InitializeCommunityPollNetwork()
    {
        _pollNet.RegisterNetMessage<MsgPollRequest>(accept: NetMessageAccept.Server);
        _pollNet.RegisterNetMessage<MsgPollReply>(message =>
        {
            if (_entitySystemManager.TryGetEntitySystem<CommunityPollClientSystem>(out var lobby))
                lobby.OnPage(message.Body);
            if (_entitySystemManager.TryGetEntitySystem<CommunityPollAdminSystem>(out var admin))
                admin.OnReply(message.Body);
        }, NetMessageAccept.Client);
    }
}
