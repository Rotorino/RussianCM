using Content.Server._RuCM.CommunityPolls;
using Content.Shared._RuCM.CommunityPolls;
using Robust.Shared.Network;

namespace Content.Server.Entry;

public sealed partial class EntryPoint
{
    [Dependency] private readonly INetManager _pollNet = default!;

    private void InitializeCommunityPollNetwork()
    {
        _pollNet.RegisterNetMessage<MsgPollRequest>(message =>
            _entSys.GetEntitySystem<CommunityPollSystem>().OnRequest(message), NetMessageAccept.Server);
        _pollNet.RegisterNetMessage<MsgPollReply>(accept: NetMessageAccept.Client);
    }
}
