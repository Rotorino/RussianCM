using Robust.Client;
using Robust.Shared;

namespace Content.Client
{
    internal static class Program
    {
        [STAThread]
        public static void Main(string[] args)
        {
            ContentStart.StartLibrary(args, new GameControllerOptions
            {
                MountOptions = new MountOptions(
                    dirMounts: new List<string> { "../../Content.CMU/Resources", "../../Content.RUMC/Resources" },
                    zipMounts: new List<string>()),
#if TOOLS
                Sandboxing = false, // RuMC edit: temporary until engine fix, XAML JIT breaks with sandbox
#endif
            });
        }
    }
}
