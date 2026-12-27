using Content.IntegrationTests.Fixtures;
using Robust.Shared.Toolshed;
using Robust.Shared.Toolshed.Syntax;

namespace Content.IntegrationTests._CMU14.Administration;

[TestFixture, NonParallelizable]
public sealed class CMUConsolePermissionTest : GameTest
{
    [Test]
    public async Task RemotePermissionsApplyToParsingAndCompletion()
    {
        await Server.WaitAssertion(() =>
        {
            var toolshed = Server.ResolveDependency<ToolshedManager>();
            var environment = toolshed.DefaultEnvironment;
            var session = ServerSession!;
            var inspector = new CommandSpec(environment.GetCommand("explain"), null);
            var allowed = new CommandSpec(environment.GetCommand("buildinfo"), null); // RuMC edit

            Assert.That(toolshed.CheckInvokable(inspector, null, out _), Is.True);
            Assert.That(toolshed.CheckInvokable(inspector, session, out _), Is.False);
            foreach (var completion in new[] { false, true })
            {
                var parser = new ParserContext("explain ", toolshed, environment, IVariableParser.Empty, session)
                {
                    GenerateCompletions = completion,
                };
                Assert.That(CommandRun.TryParse(parser, null, null, out _), Is.False);
                Assert.That(parser.Error, Is.TypeOf<CommandPermissionsUnassignedError>());
            }

            Assert.That(toolshed.CheckInvokable(allowed, session, out _), Is.True); // RuMC edit
        });
    }
}
