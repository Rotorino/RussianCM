using Content.Client.CMU14.Expeditions;
using Content.Client.CMU14.Lobby;
using Content.IntegrationTests.Fixtures;
using Content.Server.EUI;
using Robust.Client.GameObjects;
using Robust.Client.UserInterface;
using Robust.Shared.ContentPack;
using Robust.Shared.Prototypes;

namespace Content.IntegrationTests.CMU14.Expeditions;

[TestFixture]
public sealed class CMUSquadEditorTest : GameTest
{
    public override PoolSettings PoolSettings => new() { InLobby = true, Dirty = true };

    [Test]
    public async Task AdminCanOpenSquadsAndBrowseWeaponsInRegularLobby()
    {
        await Server.WaitAssertion(() => Server.ResolveDependency<EuiManager>()
            .OpenEui(new Content.Server.CMU14.Expeditions.CMUSquadPanelEui(), ServerSession!));
        await Pair.RunTicksSync(10);
        await Client.WaitAssertion(() =>
        {
            var windows = Client.ResolveDependency<IUserInterfaceManager>().WindowRoot.Children;
            var squad = windows.OfType<CMUSquadPanelWindow>().Single();
            Assert.That(squad.CommandNav.ChildCount, Is.EqualTo(4));
            Assert.That(squad.InspectNav.ChildCount, Is.EqualTo(2));
            foreach (var tab in new[] { 0, 2, 3, 1 })
            {
                squad.CommandTabs.CurrentTab = tab;
                Assert.That(squad.Deployment.Visible, Is.EqualTo(tab == 1));
                Assert.That(squad.Inspector.Visible, Is.EqualTo(tab != 1));
            }
            Assert.That(squad.NameUnit.ItemCount, Is.GreaterThan(10));
            Assert.That(squad.NameUnit.SelectedId, Is.Zero);
            Assert.That(squad.Role.ItemCount, Is.GreaterThan(10));
            Assert.That(squad.KitTarget.ItemCount, Is.EqualTo(1));
            Assert.That(squad.ResetKit.Disabled, Is.True);
            Assert.That(squad.Location.ItemCount, Is.EqualTo(3));
            Assert.That(squad.CommandTabs.CurrentTab, Is.EqualTo(1));
            var kit = new CMUOperationKitWindow();
            kit.Setup("Squad", null, "", ["RMCWeaponRifleM54C", "Pen"], CEntMan.System<SpriteSystem>(),
                Client.ResolveDependency<IPrototypeManager>(), CEntMan.ComponentFactory, _ => { }, squad: true);
            kit.OpenCentered();
            Assert.That(kit.Tiles.ChildCount, Is.EqualTo(1));
            Assert.That(kit.Tiles.Children.Single().Name, Is.EqualTo("RMCWeaponRifleM54C"));
            kit.Close();
            squad.Close();
            var code = new CMUEventCodeWindow();
            code.OpenCentered();
            Assert.That(code.SubmitButton.Primary, Is.True);
            code.Close();
            var eventPanel = new CMUEventSetupWindow();
            Assert.That(eventPanel.EventNav.ChildCount, Is.EqualTo(2));
            eventPanel.Tabs.CurrentTab = 1;
            Assert.That(eventPanel.ApplySlots, Is.Not.Null);
        });
    }
}

[TestFixture]
public sealed class CMUSquadPresetTest
{
    [Test]
    public void SaveLoadAndDeletePreserveMemberKitsAndNameUnit()
    {
        var files = new VirtualWritableDirProvider();
        var loadout = new CMUSquadPreset("Bravo", 2, "mixed", "scavenger", "balanced", "pack=CMPen",
            ["regular", "medic"], [null, "pocket1=CMPen"]);
        Assert.That(CMUSquadPreset.Write(files, 0, loadout), Is.True);
        var saved = CMUSquadPreset.Read(files, 0)!;
        Assert.That(saved.Kits, Is.EqualTo(loadout.Kits));
        Assert.That(saved.Roles, Is.EqualTo(loadout.Roles));
        Assert.That(saved.SquadKit, Is.EqualTo(loadout.SquadKit));
        Assert.That(saved.NameUnit, Is.EqualTo("auto"));
        Assert.That(CMUSquadPreset.Write(files, 0, loadout with { NameUnit = "upp" }), Is.True);
        Assert.That(CMUSquadPreset.Read(files, 0)!.NameUnit, Is.EqualTo("upp"));
        Assert.That(CMUSquadPreset.Write(files, 0, null), Is.True);
        Assert.That(CMUSquadPreset.Read(files, 0), Is.Null);
    }
}
