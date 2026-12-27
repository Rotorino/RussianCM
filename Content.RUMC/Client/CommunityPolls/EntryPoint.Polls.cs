using Content.Client.RUMC.CommunityPolls;
using Content.Shared._RuCM.CommunityPolls;
using Robust.Shared.Network;

namespace Content.Client.Entry;

public sealed partial class EntryPoint
{
    private void InitializeCommunityPollNetwork(INetManager net)
    {
        net.RegisterNetMessage<MsgPollRequest>(accept: NetMessageAccept.Server);
        net.RegisterNetMessage<MsgPollReply>(message =>
        {
            if (_entitySystemManager.TryGetEntitySystem<CommunityPollClientSystem>(out var lobby))
                lobby.OnPage(message.Body);
            if (_entitySystemManager.TryGetEntitySystem<CommunityPollAdminSystem>(out var admin))
                admin.OnReply(message.Body);
        }, NetMessageAccept.Client);
    }
}
