using System.Collections.Generic;
using System.Linq;
using Content.IntegrationTests.Fixtures;
using Content.Server.CMU14.Xenomorphs.Packs;
using Content.Shared.CMU14.Expeditions;
using Content.Shared.Maps;
using Robust.Shared.GameObjects;
using Robust.Shared.Map;
using Robust.Shared.Map.Components;

namespace Content.IntegrationTests.CMU14.Xenomorphs;

public sealed class CMUXenoWeedTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = false, Dirty = true };

    [Test]
    public async Task SeparateWeedRoutesWhileBuildersJoinCompounds()
    {
        var map = await Pair.CreateTestMap();
        AdminXenoPack? pack = null;
        var members = new List<EntityUid>();
        CMUXenoMarchComponent Job(EntityUid uid) => SEntMan.GetComponent<CMUXenoMarchComponent>(uid);
        EntityUid spare = default;
        await Server.WaitAssertion(() =>
        {
            var maps = Server.System<SharedMapSystem>();
            var plating = new Tile(Server.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
            for (var x = -40; x <= 40; x++)
            for (var y = -16; y <= 16; y++)
                maps.SetTile(map.Grid, map.Grid.Comp, new Vector2i(x, y), plating);
        });
        await Pair.RunSeconds(1);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMUXenoPackSystem>();
            Assert.That(ai.DeployPack(map.Grid, default, "Builders", 6, ref pack), Is.EqualTo(6));
            var query = SEntMan.EntityQueryEnumerator<CMUAdminXenoComponent>();
            while (query.MoveNext(out var uid, out var member))
                if (member.Pack == pack) members.Add(uid);
            Assert.That(ai.OrderPack(pack!, members, CMUXenoOrder.SetZone, default, "Auto", 64), Is.True);
            Assert.That(pack!.Zone!.Construction!.LinkEnds.Count, Is.Positive);
        });
        await Pair.RunSeconds(2);
        await Server.WaitAssertion(() =>
        {
            var crew = members.Where(u => Job(u).Job == "Seed").ToArray();
            Assert.That(crew.Length, Is.EqualTo(2));
            Assert.That(crew.All(u => Job(u) is { Caste: "Drone", Panel: null, Work: not null }), Is.True);
            Assert.That((Job(crew[0]).Work!.Value - Job(crew[1]).Work!.Value).LengthSquared, Is.AtLeast(144));
            Assert.That(members.Any(u => Job(u).Panel != null), Is.True);
            spare = crew[1];
            members.Remove(crew[0]);
            SEntMan.DeleteEntity(crew[0]);
        });
        await Pair.RunSeconds(2);
        await Server.WaitAssertion(() =>
        {
            Assert.That(Job(spare).Job, Is.EqualTo("Seed"));
            Assert.That(members.Count(u => Job(u).Job == "Seed"), Is.EqualTo(2));
        });
        await Pair.RunSeconds(45);
        await Server.WaitAssertion(() =>
        {
            var ai = Server.System<CMUXenoPackSystem>();
            var selected = pack!.Number;
            var view = ai.XenoPanelState(ref selected, "").Zone!;
            var nav = pack.Zone!.Construction!;
            var links = nav.Modules.Where(m => m.Design == "Link").Count(m => m.Tiles.All(nav.Built.Contains));
            TestContext.Progress.WriteLine($"Sources {view.Sources.Count}, resin {view.Built.Count}, completed link pieces {links}");
            Assert.That(view.Sources.Count, Is.GreaterThan(2));
            Assert.That(view.Sources.Any(p => p.LengthSquared() > 12*12), Is.True);
            Assert.That(view.Built.Count, Is.Positive);
            Assert.That(links, Is.Positive, "Workers must finish the connections they plan");
            Assert.That(ai.OrderPack(pack, members, CMUXenoOrder.ClearZone, default, "Auto"), Is.True);
            Assert.That(members.All(u => Job(u).Work == null && Job(u).Job != "Seed"), Is.True);
        });
    }
}
