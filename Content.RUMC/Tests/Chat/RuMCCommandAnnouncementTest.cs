using Content.Client.CMU14.Announce.Overlay;
using Content.IntegrationTests.Fixtures;
using Content.Server._RMC14.Marines;
using Content.Shared._RMC14.Announce;
using Content.Shared._RMC14.CCVar;
using Content.Shared._RMC14.Dropship;
using Content.Shared._RMC14.Marines;
using Content.Shared._RMC14.Marines.Announce;
using Content.Shared._RMC14.Marines.Skills;
using Content.Shared._RMC14.Rules;
using Content.Shared.CMU14.Announce.Overlay;
using Content.Shared.Corvax.TTS;
using Content.Shared.Radio.Components;
using Robust.Client.UserInterface;
using Robust.Shared.Configuration;
using Robust.Shared.GameObjects;
using Robust.Shared.Player;

namespace Content.IntegrationTests._RuMC14.Chat;

[TestFixture]
public sealed class RuMCCommandAnnouncementTest : GameTest
{
    public override PoolSettings PoolSettings => new() { Connected = true, Dirty = true };

    [Test]
    public async Task CommandOverlayRespectsSimplifiedStyleUntilOverridden()
    {
        await Client.WaitAssertion(() =>
        {
            var cfg = Client.ResolveDependency<IConfigurationManager>();
            var ui = Client.ResolveDependency<IUserInterfaceManager>().GetUIController<CMUAnnouncementUIController>();
            var original = cfg.GetCVar(RMCCVars.RMCAnnouncementStyleOverrides);
            const string group = "CMUAnnouncementMarineCommand";
            var simplified = $"MarineCommand={(int) AnnouncementDisplayPreference.Simplified}";
            try
            {
                cfg.SetCVar(RMCCVars.RMCAnnouncementStyleOverrides, simplified);
                Assert.That(ui.GetStyle(group), Is.EqualTo(AnnouncementDisplayPreference.Simplified));
                cfg.SetCVar(RMCCVars.RMCAnnouncementStyleOverrides, $"{simplified};{group}={(int) AnnouncementDisplayPreference.Stylized}");
                Assert.That(ui.GetStyle(group), Is.EqualTo(AnnouncementDisplayPreference.Stylized));
            }
            finally
            {
                cfg.SetCVar(RMCCVars.RMCAnnouncementStyleOverrides, original);
            }
        });
    }

    [Test]
    public async Task GovforUsesOneCommandOverlayAndKeepsSpeech()
    {
        const string order = "Браво, удерживайте [КПП].\nАльфа, к шаттлу!";
        var map = await Pair.CreateTestMap();
        var original = ServerSession!.AttachedEntity;
        var overlays = new List<CMUAnnouncementOverlayMsg>();
        var classic = new List<AnnouncementNetData>();
        var speech = new List<string>();
        var sender = EntityUid.Invalid;
        var portrait = NetEntity.Invalid;
        await Client.WaitPost(() =>
        {
            var probe = Client.System<RuMCCommandAnnouncementProbe>();
            probe.Overlay += overlays.Add;
            probe.Classic += classic.Add;
        });
        try
        {
            await Server.WaitPost(() =>
            {
                sender = SEntMan.SpawnAtPosition("CMMobHuman", map.GridCoords);
                portrait = SEntMan.GetNetEntity(sender);
                Server.System<SkillsSystem>().SetSkill(sender, "RMCSkillLeadership", 3);
                SEntMan.EnsureComponent<MarineComponent>(sender).Faction = "govfor";
                SEntMan.EnsureComponent<ActiveRadioComponent>(sender).Channels.Add("radioGovforCommand");
                Server.PlayerMan.SetAttachedEntity(ServerSession!, sender);
                Server.System<RuMCCommandAnnouncementProbe>().Speech += speech.Add;
            });
            await Pair.RunUntilSynced();

            await Server.WaitAssertion(() =>
            {
                void Announce(string prototype, string text)
                {
                    var computer = SEntMan.SpawnAtPosition(prototype, map.GridCoords);
                    SEntMan.EventBus.RaiseLocalEvent(computer, new MarineCommunicationsComputerMsg(text)
                    {
                        Actor = sender,
                        UiKey = MarineCommunicationsComputerUI.Key,
                    });
                }

                Announce("AU14TabletGovfor", order);
                Announce("RMCGroundsideOperationsConsoleGovfor", "На позиции!");
                var announce = Server.System<MarineAnnounceSystem>();
                announce.AnnounceSigned(sender, "По местам!", filter: Filter.SinglePlayer(ServerSession!), excludeSurvivors: false);
                announce.AnnounceSigned(sender, "OPFOR", filter: Filter.SinglePlayer(ServerSession!), faction: "opfor");
                SEntMan.EnsureComponent<RMCPlanetComponent>(map.MapUid);
                var lz = SEntMan.SpawnAtPosition("CMDropshipDestination", map.GridCoords);
                Assert.That(Server.System<SharedDropshipSystem>().TryDesignatePrimaryLZ(sender, lz), Is.True);
                Assert.That(speech, Has.Count.EqualTo(5));
                Assert.That(speech[0], Is.EqualTo(order.Replace("\n", ". ")));
            });
            await Pair.RunTicksSync(5);
            await Client.WaitAssertion(() =>
            {
                Assert.That(overlays, Has.Count.EqualTo(4));
                Assert.That(overlays[0].Text, Is.EqualTo(order));
                Assert.That(overlays[1].Text, Is.EqualTo("На позиции!"));
                Assert.That(overlays[2].Text, Is.EqualTo("По местам!"));
                foreach (var card in overlays)
                {
                    Assert.That(card.Preset.Id, Is.EqualTo("CMUAnnouncementMarineCommand"));
                    Assert.That(card.Portrait, Is.EqualTo(portrait));
                }

                static float TextSize(CMUAnnouncementPresetComponent preset, int length) =>
                    preset.FontSize * preset.Scale * CMUAnnouncementText.GetLengthScale(preset, length);

                var presets = Client.System<CMUAnnouncementOverlaySystem>();
                Assert.That(presets.TryGetPreset(overlays[0].Preset, out var govfor), Is.True);
                foreach (var id in new[] { "CMUAnnouncementLasalleHIG", "RuMCAnnouncementCellCommand" })
                {
                    Assert.That(presets.TryGetPreset(id, out var reference), Is.True);
                    Assert.That(govfor.Font, Is.EqualTo(reference.Font));
                    foreach (var length in new[] { order.Length, 200, 500 })
                    {
                        Assert.That(TextSize(govfor, length), Is.EqualTo(TextSize(reference, length)), id);
                    }
                }

                Assert.That(classic, Has.Count.EqualTo(1));
                Assert.That(classic[0].ConfigId, Does.StartWith("OpforCommand"));
                Assert.That(classic[0].Text, Is.EqualTo(new[] { "OPFOR" }));
            });
        }
        finally
        {
            await Client.WaitPost(() =>
            {
                var probe = Client.System<RuMCCommandAnnouncementProbe>();
                probe.Overlay -= overlays.Add;
                probe.Classic -= classic.Add;
            });
            await Server.WaitPost(() =>
            {
                Server.System<RuMCCommandAnnouncementProbe>().Speech -= speech.Add;
                Server.PlayerMan.SetAttachedEntity(ServerSession!, original);
            });
        }
    }
}

public sealed class RuMCCommandAnnouncementProbe : EntitySystem
{
    public event Action<CMUAnnouncementOverlayMsg>? Overlay;
    public event Action<AnnouncementNetData>? Classic;
    public event Action<string>? Speech;

    public override void Initialize()
    {
        SubscribeNetworkEvent<CMUAnnouncementOverlayMsg>(msg => Overlay?.Invoke(msg));
        SubscribeNetworkEvent<AnnouncementNetMessage>(msg => Classic?.Invoke(msg.Data));
        SubscribeLocalEvent<RMCAnnouncementMadeEvent>(msg => Speech?.Invoke(msg.RawMessage));
    }
}
