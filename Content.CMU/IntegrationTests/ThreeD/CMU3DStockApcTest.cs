using Content.Shared.APC;
using Content.Shared.Wires;
using System;
using System.Numerics;
using Content.Client.CMU14.ThreeD;
using Content.Client.CMU14.ThreeD.Scene;
using Content.IntegrationTests.Fixtures;
using Content.Shared.CMU14.ThreeD;
using Robust.Client.GameObjects;

namespace Content.IntegrationTests.CMU14.ThreeD;

[TestFixture]
public sealed class CMU3DStockApcTest : GameTest
{
    [Test]
    public async Task ControllerFollowsPanelChargeAndChannel()
    {
        await Client.WaitAssertion(() =>
        {
            using var lease = Client.ResolveDependency<CMU3DModelLibrary>().AcquireWorld();
            var catalog = new CMU3DSceneCatalog(CProtoMan.EnumeratePrototypes<CMU3DModelPrototype>(), _ => null);
            var maps = Client.System<SharedMapSystem>();
            var scene = Client.System<CMU3DLiveSceneSystem>();
            var map = maps.CreateMap(out var mapId);
            try
            {
                var grid = maps.CreateGridEntity(mapId);
                var tile = new Tile(Client.ResolveDependency<ITileDefinitionManager>()["Plating"].TileId);
                for (var y = -1; y <= 1; y++)
                    maps.SetTile(grid, new Vector2i(0,y), tile);
                var point = new EntityCoordinates(grid, new Vector2(.5f));
                const string proto = "APCHyperCapacity";
                var uid = CEntMan.SpawnAttachedTo(proto, point);
                var model = catalog.Resolve(proto)!.Value.Model;
                var sprite = CEntMan.GetComponent<SpriteComponent>(uid);
                var appearance = Client.System<AppearanceSystem>();

                void Check(ApcChargeState charge, ApcChannelState channel, bool panel, string expected)
                {
                    appearance.SetData(uid, ApcVisuals.ChargeState, charge);
                    appearance.SetData(uid, ApcVisuals.ChannelState, channel);
                    appearance.SetData(uid, WiresVisuals.MaintenancePanelState, panel);
                    appearance.OnChangeData(uid, sprite);
                    Assert.That(scene.TrySpriteParts(sprite, model, out var parts, out var key), Is.True);
                    Assert.That(key, Is.EqualTo(expected));
                    Assert.That(parts.Count, Is.InRange(model.Parts.Count, 128));
                }

                Check(ApcChargeState.Full, ApcChannelState.On, true, "base:0|panel:0|display-full:0|channel-on:0");
                Check(ApcChargeState.Full, ApcChannelState.Off, false, "base:0|display-full:0");
                Check(ApcChargeState.Lack, ApcChannelState.BreakerOpen, false, "base:0|display-lack:0|channel-disconnected:0");
                Check(ApcChargeState.Emag, ApcChannelState.On, false, "base:0|emag-unlit:0");
            }
            finally
            {
                CEntMan.DeleteEntity(map);
            }
        });
    }
}
