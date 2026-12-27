using Content.Client._RuMC14.Cassette;
using Content.Shared._RuMC14.Cassette;
using Robust.Shared.GameObjects;

namespace Content.IntegrationTests._RuMC14.Cassette;

[TestFixture]
public sealed class RuMCCassetteStartupTest
{
    [Test]
    public void EarlyCacheRequestGetsAReplyBeforeClientSystemsStart()
    {
        var systems = new EntitySystemManager();
        var request = new RuMCCassetteTrackCacheRequestMsg { RequestId = Guid.NewGuid() };

        var reply = RuMCDynamicCassetteSystem.TrackCacheReply(systems, request);

        Assert.That(reply.RequestId, Is.EqualTo(request.RequestId));
        Assert.That(reply.TrackIds, Is.Empty);
    }
}
