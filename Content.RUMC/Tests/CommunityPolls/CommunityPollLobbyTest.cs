using System.IO;
using System.IO.Compression;
using System.Text;
using Robust.Shared.ContentPack;
using Robust.Shared.GameStates;
using Robust.Shared.Network;
using Robust.Shared.Replays;
using Robust.Shared.Serialization;
using Robust.Shared.Utility;
using Content.Client.CMU14.UserInterface;
using Content.Client.Administration.UI.Tabs;
using Content.Client.Administration.Managers;
using Content.Server.Administration;
using Content.Server.Administration.Managers;
using Content.Shared.Administration;
using Content.Shared._RuCM.CommunityPolls;
using Robust.Client.UserInterface.CustomControls;
using Content.Client.Lobby.UI;
using Content.Client.RUMC.CommunityPolls;
using Content.IntegrationTests.Fixtures;
using Content.Server.Database;
using Content.Shared.CCVar;
using Robust.Client.UserInterface;
using Robust.Client.UserInterface.Controls;
using Robust.Shared.Input;

namespace Content.IntegrationTests._RuCM.CommunityPolls;

[TestFixture, NonParallelizable]
public sealed class CommunityPollLobbyTest : GameTest
{
    // The test ballot and immutable vote would persist in the next lobby's game database.
    public override PoolSettings PoolSettings => new() { InLobby = true, Destructive = true };

    [Test]
    public async Task BothLayoutsShowTheSamePollAndClearTheBadgeAfterVoting()
    {
        var db = Server.ResolveDependency<IServerDbManager>();
        var poll = await db.CreateCommunityPollAsync("Какой режим выбрать для следующего раунда?",
            ["Первый вариант", "Второй вариант"], DateTime.UtcNow.AddDays(1));
        var available = await db.GetPollCardsAsync(ServerSession!.UserId, null);
        Assert.That(available.Single(p => p.Id == poll.Id).Answered, Is.False);
        var ui = Client.ResolveDependency<IUserInterfaceManager>();
        var lobby = (LobbyGui) ui.ActiveScreen!;
        var shortcut = lobby.FindControl<CommunityPollButton>("PollShortcut");
        var system = Client.System<CommunityPollClientSystem>();
        await Client.WaitAssertion(() =>
        {
            Client.CfgMan.SetCVar(CCVars.CMULobbyTerminal, false);
            Assert.That(shortcut.Parent, Is.SameAs(lobby.JoinRoundButton.Parent!.Parent));
            Assert.That(shortcut.VisibleInTree, Is.True);
            Client.CfgMan.SetCVar(CCVars.CMULobbyTerminal, true);
            Assert.That(shortcut.Parent, Is.SameAs(lobby.FindControl<BoxContainer>("Dock")));
            Assert.That(shortcut.VisibleInTree, Is.True);
        });
        await WaitFor(() => system.Unanswered == 1);
        await Click(shortcut);
        var window = ui.WindowRoot.Children.OfType<CommunityPollWindow>().Single();
        await WaitFor(() => !window.FindControl<Button>("Reload").Disabled);
        var confirm = window.FindControl<Button>("Confirm");
        await Client.WaitAssertion(() =>
        {
            Assert.That(confirm.Disabled, Is.True);
            foreach (var size in new[] { new Vector2(640, 400), new Vector2(1040, 660) })
            {
                window.SetSize = size;
                window.Measure(size);
                window.Arrange(new UIBox2(Vector2.Zero, size));
                var sidebar = window.FindControl<BoxContainer>("Sidebar");
                Assert.That(sidebar.Width, Is.InRange(size.X * 0.22f, size.X * 0.36f));
                Assert.That(confirm.GlobalPosition.Y + confirm.Height, Is.LessThanOrEqualTo(window.GlobalPosition.Y + size.Y));
            }
        });
        var choices = window.FindControl<BoxContainer>("Details").Children.OfType<ContainerButton>().ToArray();
        Assert.That(choices, Has.Length.EqualTo(2));
        await Click(choices[1]);
        Assert.That(confirm.Disabled, Is.False);
        // Selecting an option redraws the controls. Refresh must preserve the new selection.
        var selected = window.FindControl<BoxContainer>("Details").Children.OfType<ContainerButton>().Last();
        await Click(window.FindControl<Button>("Reload"));
        await WaitFor(() => !window.FindControl<Button>("Reload").Disabled);
        Assert.That(confirm.Disabled, Is.False, "An unchanged list must keep the draft.");
        Assert.That(window.FindControl<BoxContainer>("Details").Children, Does.Contain(selected));
        await Click(confirm);
        await WaitFor(() => system.Unanswered == 0 && !confirm.VisibleInTree);
        var result = await db.GetCommunityPollResultsAsync(poll.Id);
        Assert.That(result!.Options.Select(o => o.Votes), Is.EqualTo(new[] { 0, 1 }));
        await Client.WaitAssertion(() =>
        {
            Assert.That(window.FindControl<BoxContainer>("Details").Children.OfType<ContainerButton>(), Is.Empty);
            window.Close();
        });

        // Simulate a lobby refresh burst with one voter and 99 distinct, unvoted session ids.
        var users = Enumerable.Range(0, 100).Select(i =>
            i == 0 ? ServerSession!.UserId : new NetUserId(Guid.NewGuid())).ToArray();
        var badges = await Task.WhenAll(users.Select(db.GetPollBadgeAsync));
        var pages = await Task.WhenAll(users.Select(id => db.GetPollCardsAsync(id, null)));
        for (var i = 0; i < users.Length; i++)
        {
            Assert.That(badges[i].Count, Is.EqualTo(i == 0 ? 0 : 1));
            Assert.That(pages[i].Single().Answered, Is.EqualTo(i == 0));
            Assert.That(pages[i].Single().TotalVotes, Is.EqualTo(1));
        }
    }

    [Test]
    public async Task AdminNeedsHostToPublishAndCloseAndPlayersCanAnswerAllFourKinds()
    {
        var db = Server.ResolveDependency<IServerDbManager>();
        var manager = (AdminManager) Server.ResolveDependency<IAdminManager>();
        var clientAdmin = Client.ResolveDependency<IClientAdminManager>();
        var session = ServerSession!;
        var ui = Client.ResolveDependency<IUserInterfaceManager>();
        var admin = new Admin
        {
            UserId = session.UserId.UserId,
            Flags = AdminFlagsHelper.FlagsToNames(AdminFlags.Admin).Select(f => new AdminFlag { Flag = f }).ToList(),
        };
        await Server.WaitPost(() => Server.CfgMan.SetCVar(CCVars.ConsoleLoginLocal, false));
        await db.AddAdminAsync(admin);
        await Server.WaitPost(() => manager.ReloadAdmin(session));
        await Pair.RunTicksSync(10);
        await WaitFor(() => clientAdmin.HasFlag(AdminFlags.Admin) && !clientAdmin.HasFlag(AdminFlags.Host));
        var system = Client.System<CommunityPollAdminSystem>();
        await Server.WaitPost(() => Server.CfgMan.SetCVar(Robust.Shared.CVars.ReplayClientRecordingEnabled, true));
        await Pair.RunTicksSync(16);
        var recording = Client.ResolveDependency<IReplayRecordingManager>();
        var memory = new VirtualWritableDirProvider();
        await Client.WaitAssertion(() =>
        {
            Client.CfgMan.SetCVar(Robust.Shared.CVars.ReplayMakeContentBundle, false);
            Assert.That(recording.TryStartRecording(memory, "poll-privacy"), Is.True);
        });
        await Client.WaitPost(() =>
        {
            Client.ResolveDependency<INetManager>().ClientSendMessage(new MsgPollRequest
            {
                Action = PollAction.Create, Title = "Denied", Minutes = 10, OperationId = Guid.NewGuid(),
                Questions = [new PollQuestionDraft("Denied", PollQuestionKind.ShortText, [])],
            });
        });
        await Pair.RunTicksSync(20);
        await Client.WaitPost(() => system.Open());
        var panel = ui.WindowRoot.Children.OfType<CommunityPollWindow>().Single();
        await WaitFor(() => !panel.FindControl<Button>("Reload").Disabled);
        Assert.That(panel.FindControl<Button>("CreatePoll").Visible, Is.False);
        Assert.That(await db.GetActiveCommunityPollsAsync(), Is.Empty);

        admin.Flags = AdminFlagsHelper.FlagsToNames(AdminFlags.Host | AdminFlags.Admin)
            .Select(f => new AdminFlag { Flag = f }).ToList();
        await db.UpdateAdminAsync(admin);
        await Server.WaitPost(() => manager.ReloadAdmin(session));
        await WaitFor(() => clientAdmin.HasFlag(AdminFlags.Host));
        CommunityPollAdminButton shortcut = null!;
        ServerTab serverTab = null!;
        await Client.WaitPost(() =>
        {
            serverTab = new ServerTab();
            ui.WindowRoot.AddChild(serverTab);
            shortcut = serverTab.FindControl<CommunityPollAdminButton>("CommunityPolls");
        });
        Assert.That(shortcut.VisibleInTree, Is.True);
        await Click(shortcut);
        await Client.WaitPost(() => serverTab.Release());
        panel = ui.WindowRoot.Children.OfType<CommunityPollWindow>().Single();
        await WaitFor(() => !panel.FindControl<Button>("Reload").Disabled);
        await Click(panel.FindControl<Button>("CreatePoll"));
        var editor = ui.WindowRoot.Children.OfType<PollEditorWindow>().Single();
        for (var i = 0; i < 3; i++)
            await Click(editor.FindControl<Button>("AddQuestion"));
        await Client.WaitPost(() =>
        {
            editor.FindControl<LineEdit>("PollTitle").Text = "Four questions";
            var questions = editor.FindControl<BoxContainer>("Questions").Children.ToArray();
            for (var i = 0; i < questions.Length; i++)
            {
                var body = questions[i].Children.OfType<BoxContainer>().Single();
                body.Children.OfType<LineEdit>().Single().Text = $"Question {i + 1}";
                var rows = body.Children.OfType<BoxContainer>().ToArray();
                rows[0].Children.OfType<OptionButton>().Single().SelectId(i);
                var index = 0;
                foreach (var row in rows[1].Children)
                    row.Children.OfType<LineEdit>().Single().Text = $"Choice {++index}";
            }
        });
        var required = editor.FindControl<BoxContainer>("Questions").Children
            .Select(q => q.Children.OfType<BoxContainer>().Single().Children.OfType<CheckBox>().Single()).ToArray();
        Assert.That(required.All(box => box.Pressed), Is.True);
        await Click(required[0]);
        await Click(required[2]);
        await Click(editor.FindControl<Button>("Publish"));
        await WaitFor(() => !editor.VisibleInTree && !panel.FindControl<Button>("Reload").Disabled);
        var poll = (await db.GetActiveCommunityPollsAsync()).Single();
        Assert.That(poll.Questions.Length, Is.EqualTo(4));
        Assert.That(poll.Questions.Select(q => q.IsRequired), Is.EqualTo(new[] { false, true, false, true }));
        Assert.That(panel.FindControl<Button>("EndPoll").Visible, Is.True);
        await Client.WaitPost(() => panel.Close());

        var lobby = (LobbyGui) ui.ActiveScreen!;
        await WaitFor(() => Client.System<CommunityPollClientSystem>().Unanswered == 1);
        await Click(lobby.FindControl<CommunityPollButton>("PollShortcut"));
        var window = ui.WindowRoot.Children.OfType<CommunityPollWindow>().Single();
        await WaitFor(() => !window.FindControl<Button>("Reload").Disabled);
        var details = window.FindControl<BoxContainer>("Details");
        var confirm = window.FindControl<Button>("Confirm");
        await Client.WaitPost(() =>
        {
            details.Children.OfType<LineEdit>().Single().SetText("   ", true);
            details.Children.OfType<TextEdit>().Single().InsertAtCursor("Long\nanswer");
        });
        Assert.That(confirm.Disabled, Is.True);
        foreach (var i in new[] { 0, 0, 2, 3 })
            await Click(details.Children.OfType<ContainerButton>().ElementAt(i));
        Assert.That(confirm.Disabled, Is.False);
        await Click(confirm);
        await WaitFor(() => !confirm.VisibleInTree);
        var saved = (await db.GetCommunityPollResultsAsync(poll.Id))!;
        Assert.That(saved.Questions.Select(q => q.Respondents), Is.EqualTo(new[] { 0, 1, 0, 1 }));
        Assert.That(await db.GetCommunityPollTextsAsync(poll.Id, 4, 0), Is.EqualTo(new[] { "Long\nanswer" }));
        Assert.That((await db.GetCommunityPollResultsAsync(poll.Id))!.Questions[1].Options.Select(o => o.Votes),
            Is.EqualTo(new[] { 1, 1 }));
        await Client.WaitPost(() =>
        {
            window.Close();
            system.Open();
        });
        panel = ui.WindowRoot.Children.OfType<CommunityPollWindow>().Single();
        await WaitFor(() => !panel.FindControl<Button>("Reload").Disabled);
        var results = panel.FindControl<BoxContainer>("Details");
        Assert.That(results.Children.OfType<BoxContainer>().SelectMany(c => c.Children.OfType<ProgressBar>()),
            Has.Exactly(4).Items);
        await Click(results.Children.OfType<Button>().Last());
        await WaitFor(() => ui.WindowRoot.Children.Any(c => c.GetType() == typeof(DefaultWindow)));
        await Client.WaitPost(() =>
        {
            ui.WindowRoot.Children.OfType<DefaultWindow>().Single(c => c.GetType() == typeof(DefaultWindow)).Close();
            Client.ResolveDependency<INetManager>().ClientSendMessage(new MsgPollRequest
                { Action = PollAction.Close, PollId = poll.Id });
        });
        await Pair.RunTicksSync(20);
        Assert.That((await db.GetPastCommunityPollsAsync()).Single().Id, Is.EqualTo(poll.Id));

        Task finish = Task.CompletedTask;
        await Client.WaitPost(() =>
        {
            recording.StopRecording();
            finish = recording.WaitWriteTasks();
        });
        await finish.WaitAsync(TimeSpan.FromSeconds(15));
        await Client.WaitAssertion(() => AssertPrivateReplay(memory, Client.ResolveDependency<IRobustSerializer>()));
    }

    private static void AssertPrivateReplay(VirtualWritableDirProvider memory, IRobustSerializer serializer)
    {
        using var raw = memory.Open(new ResPath("/replays/poll-privacy.zip"), FileMode.Open, FileAccess.Read, FileShare.Read);
        using var archive = new MemoryStream();
        raw.CopyTo(archive);
        archive.Position = 0;
        using var zip = new ZipArchive(archive, ZipArchiveMode.Read);
        var changed = false;
        foreach (var entry in zip.Entries.Where(x => x.Name.StartsWith("data_", StringComparison.Ordinal)))
        {
            using var src = entry.Open();
            src.ReadExactly(new byte[4]);
            using var stream = new ZStdDecompressStream(src, false);
            using var data = new MemoryStream();
            stream.CopyTo(data);
            Assert.That(Encoding.UTF8.GetString(data.ToArray()), Does.Not.Contain("Long\nanswer"));
            data.Position = 0;
            while (data.Position < data.Length)
            {
                serializer.DeserializeDirect(data, out GameState _);
                serializer.DeserializeDirect(data, out ReplayMessage msg);
                changed |= msg.Messages.OfType<CommunityPollChangedEvent>().Any();
                Assert.That(msg.Messages.OfType<PollReply>(), Is.Empty);
            }
        }
        // Positive control: the public invalidation must be present in the very same recording.
        Assert.That(changed, Is.True);
    }

    private async Task WaitFor(Func<bool> done)
    {
        var until = DateTime.UtcNow.AddSeconds(12);
        while (DateTime.UtcNow < until)
        {
            var ready = false;
            await Client.WaitPost(() =>
            {
                Client.System<CommunityPollClientSystem>().FrameUpdate(0);
                Client.System<CommunityPollAdminSystem>().FrameUpdate(0);
                ready = done();
            });
            if (ready)
                return;
            await Pair.RunTicksSync(3);
        }
        Assert.Fail("Timed out waiting for the lobby poll response.");
    }

    private async Task Click(Control button)
    {
        var position = new ScreenCoordinates(button.GlobalPixelPosition, button.Root!.Window!.Id);
        foreach (var key in new[] { BoundKeyState.Down, BoundKeyState.Up })
            await Client.DoGuiEvent(button, new GUIBoundKeyEventArgs(EngineKeyFunctions.UIClick,
                key, position, true, default, default));
        await Pair.RunTicksSync(1);
    }
}
