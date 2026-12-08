using System.Reflection;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using Serilog;
using OpenMir2;
using OpenMir2.Data;
using OpenMir2.Packets.ClientPackets;
using ScriptSystem;
using ScriptSystem.Consts;
using ScriptSystem.Processings;
using SystemModule;
using SystemModule.Actors;
using SystemModule.Conf;
using SystemModule.Conf.Model;
using SystemModule.Data;
using SystemModule.SubSystem;

Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
using var testLogger = new Serilog.LoggerConfiguration().WriteTo.Console().CreateLogger();
LogService.Logger = testLogger;
int passed = 0;
void Test(string name, Action body)
{
    body();
    passed++;
    Console.WriteLine($"PASS {name}");
}
void Require(bool value, string message = "断言失败")
{
    if (!value) throw new Exception(message);
}
(IPlayerActor Player, TestItems Items) Setup(int count = 3)
{
    var player = DispatchProxy.Create<IPlayerActor, TestPlayer>();
    player.ItemList = Enumerable.Range(1, count)
        .Select(i => new UserItem { Index = 1, MakeIndex = i }).ToList();
    player.Gold = 1000;
    player.WAbil = new Ability { MaxWeight = 1000, Weight = (ushort)(count * 2) };
    return (player, new TestItems());
}

Test("三件扣除后只获得一件成品并更新负重", () =>
{
    var (p, db) = Setup();
    Require(EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 1 && p.ItemList[0].Index == 2 && p.Gold == 1000);
    Require(p.WAbil.Weight == 2);
    var proxy = (TestPlayer)(object)p;
    Require(proxy.Calls.Count(c => c == "SendDelItems") == 3);
    Require(proxy.Calls.Count(c => c == "SendAddItem") == 1);
});
Test("两件不足不扣金币或材料", () =>
{
    var (p, db) = Setup(2);
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 100, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 2 && p.Gold == 1000);
});
Test("金币不足不消耗", () =>
{
    var (p, db) = Setup();
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 1001, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 3 && p.Gold == 1000);
});
Test("金币费用只扣一次", () =>
{
    var (p, db) = Setup();
    Require(EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 1000, out _, nextRoll: bound => 0));
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 1000, out _, nextRoll: bound => 0));
    Require(p.Gold == 0 && p.ItemList.Count == 1);
});
Test("10%成功率边界：0到9成功，10到99失败并消耗三件", () =>
{
    int successes = 0;
    for (int roll = 0; roll < 100; roll++)
    {
        var (p, db) = Setup();
        bool result = EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0,
            out string message, nextRoll: bound => roll);
        if (result) successes++;
        Require(result == (roll < 10));
        Require(p.ItemList.Count == (result ? 1 : 0));
        Require(p.WAbil.Weight == (result ? 2 : 0));
        Require(result || message.Contains("已消耗"));
    }
    Require(successes == EquipmentFusion.SuccessPercent && successes == 10);
});
Test("失败后重复点击不会再次扣费或产生装备", () =>
{
    var (p, db) = Setup();
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 100, out _, nextRoll: bound => 99));
    Require(p.ItemList.Count == 0 && p.Gold == 900);
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 100, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 0 && p.Gold == 900);
    Require(!((TestPlayer)(object)p).Calls.Contains("SendAddItem"));
});
Test("缺失成品数据库时材料完整保留", () =>
{
    var (p, db) = Setup();
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "不存在", 0, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 3);
});
Test("成品工厂失败不消耗", () =>
{
    var (p, db) = Setup(); db.CreationFails = true;
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 100, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 3 && p.Gold == 1000);
});
Test("同一件装备的重复序号不能算作三件", () =>
{
    var (p, db) = Setup(); p.ItemList[1].MakeIndex = p.ItemList[0].MakeIndex;
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 3);
});
Test("满背包合成净减少两格且不掉落成品", () =>
{
    var (p, db) = Setup(Grobal2.MaxBagItem);
    Require(EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == Grobal2.MaxBagItem - 2);
    Require(!((TestPlayer)(object)p).Calls.Contains("DropItemDown"));
});
Test("成品超重不消耗材料", () =>
{
    var (p, db) = Setup(); p.WAbil.MaxWeight = 6; db.Output.Weight = 10;
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 3);
});
foreach (string state in new[] { "Death", "Ghost", "Dealing", "BoEmergencyClose" })
{
    Test($"{state}状态不能合成", () =>
    {
        var (p, db) = Setup(); ((TestPlayer)(object)p).Values[state] = true;
        Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0, out _, nextRoll: bound => 0));
        Require(p.ItemList.Count == 3);
    });
}
Test("100个并发重复请求只成功一次", () =>
{
    var (p, db) = Setup(); int success = 0;
    Parallel.For(0, 100, attemptIndex =>
    {
        if (EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0, out _, nextRoll: bound => 0))
            Interlocked.Increment(ref success);
    });
    Require(success == 1 && p.ItemList.Count == 1);
});
Test("不同装备不能混合凑数", () =>
{
    var (p, db) = Setup(); p.ItemList[2].Index = 2;
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 3);
});
Test("负金币、同级产出和叠加物品均拒绝", () =>
{
    var (p, db) = Setup();
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", -1, out _, nextRoll: bound => 0));
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链", 0, out _, nextRoll: bound => 0));
    db.Material.OverlapItem = 1;
    Require(!EquipmentFusion.TryFuse(p, db, "雷霆项链", "雷霆项链+1", 0, out _, nextRoll: bound => 0));
    Require(p.ItemList.Count == 3);
});
Test("NPC指令通过真实命令分发器执行", () =>
{
    var (p, db) = Setup(); SystemShare.ItemSystem = db;
    var executor = new ExecutionProcessingSys(); executor.Initialize();
    bool success = true;
    executor.Execute(null, p, new QuestActionInfo
    {
        nCmdCode = (int)ExecutionCode.Fuse3, sParam1 = "雷霆项链", sParam2 = "雷霆项链+1", nParam3 = 0
    }, ref success);
    Require(p.ItemList.Count == (success ? 1 : 0));
});
Test("旧指令和条件仍解析为其真实枚举值", () =>
{
    var parser = new ScriptParsers();
    var parseAction = typeof(ScriptParsers).GetMethod("LoadScriptFileQuestAction", BindingFlags.Instance | BindingFlags.NonPublic);
    foreach (var (line, command) in new[]
    {
        ("TAKE 雷霆项链 3", ExecutionCode.Take), ("GIVE 雷霆项链 1", ExecutionCode.Give),
        ("MAPMOVE 3 330 330", ExecutionCode.MapMove), ("SET [1] 1", ExecutionCode.Set),
        ("FUSE3 雷霆项链 雷霆项链+1 0", ExecutionCode.Fuse3)
    })
    {
        object[] arguments = { line, new QuestActionInfo() };
        Require((bool)parseAction.Invoke(parser, arguments));
        Require(((QuestActionInfo)arguments[1]).nCmdCode == (int)command, line);
    }
    var parseCondition = typeof(ScriptParsers).GetMethod("LoadScriptFileQuestCondition", BindingFlags.Instance | BindingFlags.NonPublic);
    foreach (var (line, command) in new[]
    {
        ("CHECKITEM 雷霆项链 3", ConditionCode.CHECKITEM), ("RANDOM 3", ConditionCode.RANDOM),
        ("CHECK [1] 1", ConditionCode.CHECK)
    })
    {
        object[] arguments = { line, new QuestConditionInfo() };
        Require((bool)parseCondition.Invoke(parser, arguments));
        Require(((QuestConditionInfo)arguments[1]).CmdCode == (int)command, line);
    }
});
Test("配置重载也不能打开充值、商铺和计时收费", () =>
{
    string path = Path.GetTempFileName();
    try
    {
        File.WriteAllText(path, "[Server]\nPayMentMode=3\n");
        Require(!new GameSvrConf().ClientConf.boShowGameShop);
        SystemShare.Config.ClientConf.boShowGameShop = true;
        SystemShare.Config.ClientConf.boShowRecharging = true;
        new ServerConf(path).LoadConfig();
        Require(SystemShare.Config.PayMentMode == 1);
        Require(!SystemShare.Config.ClientConf.boShowGameShop && !SystemShare.Config.ClientConf.boShowRecharging);
    }
    finally { File.Delete(path); }
});
Test("270条生成配方通过真实NPC解析器且菜单链接完整", () =>
{
    var root = new DirectoryInfo(AppContext.BaseDirectory);
    while (root != null && !File.Exists(Path.Combine(root.FullName, "OpenMir2.sln"))) root = root.Parent;
    Require(root != null, "未找到源码根目录");
    string content = Path.Combine(root.FullName, "retro", "content");
    var expected = JsonDocument.Parse(File.ReadAllText(Path.Combine(content, "recipes.json")))
        .RootElement.EnumerateArray().Select(r => (r.GetProperty("material").GetString(),
            r.GetProperty("result").GetString())).ToHashSet();
    int count = 0;
    var parser = new ScriptParsers();
    foreach (var file in Directory.GetFiles(Path.Combine(content, "Mir200", "Envir", "Market_Def"), "*.txt"))
    {
        var npc = DispatchProxy.Create<INormNpc, TestNpc>();
        parser.LoadScript(npc, Path.GetDirectoryName(file), Path.GetFileNameWithoutExtension(file));
        var records = npc.ScriptList.SelectMany(s => s.RecordList).ToDictionary(p => p.Key, p => p.Value);
        Require(records.ContainsKey("@main"), file);
        string text = File.ReadAllText(file, Encoding.GetEncoding("gb2312"));
        foreach (Match link in Regex.Matches(text, @"/(@[A-Za-z0-9_]+)>"))
            Require(link.Groups[1].Value == "@exit" || records.ContainsKey(link.Groups[1].Value), link.Value);
        foreach (var action in records.Values.SelectMany(r => r.ProcedureList).SelectMany(p => p.ActionList))
        {
            if (action.nCmdCode != (int)ExecutionCode.Fuse3) continue;
            Require(action.nParam3 == 0 && expected.Remove((action.sParam1, action.sParam2)), file);
            count++;
        }
    }
    Require(count == 270 && expected.Count == 0, $"只解析到{count}条配方");
});
Console.WriteLine($"{passed} tests passed.");

public class TestNpc : DispatchProxy
{
    /// <summary>实际解析器加载的脚本列表。</summary>
    public List<SystemModule.ScriptInfo> Scripts = new();
    protected override object Invoke(MethodInfo method, object[] args)
    {
        if (method.Name == "AddScript") Scripts.Add((SystemModule.ScriptInfo)args[0]);
        if (method.Name == "get_ScriptList") return Scripts;
        return method.ReturnType == typeof(void) ? null :
            method.ReturnType.IsValueType ? Activator.CreateInstance(method.ReturnType) : null;
    }
}

public class TestPlayer : DispatchProxy
{
    /// <summary>测试玩家的属性存储。</summary>
    public Dictionary<string, object> Values = new();
    /// <summary>服务端向客户端发送的消息记录。</summary>
    public List<string> Calls = new();
    protected override object Invoke(MethodInfo method, object[] args)
    {
        if (method.Name.StartsWith("set_")) { Values[method.Name[4..]] = args[0]; return null; }
        if (method.Name.StartsWith("get_"))
            return Values.TryGetValue(method.Name[4..], out var value) ? value :
                method.ReturnType.IsValueType ? Activator.CreateInstance(method.ReturnType) : null;
        Calls.Add(method.Name);
        return method.ReturnType == typeof(void) ? null :
            method.ReturnType.IsValueType ? Activator.CreateInstance(method.ReturnType) : null;
    }
}

public class TestItems : IItemSystem
{
    /// <summary>基础装备模板。</summary>
    public StdItem Material = new() { Name = "雷霆项链", StdMode = 20, Weight = 2 };
    /// <summary>升级装备模板。</summary>
    public StdItem Output = new() { Name = "雷霆项链+1", StdMode = 20, Weight = 2 };
    /// <summary>模拟成品创建失败。</summary>
    public bool CreationFails;
    /// <summary>测试物品的唯一编号。</summary>
    private int nextId = 10000;
    public int ItemCount => 3;
    public ushort GetStdItemIdx(string name) => name == Material.Name ? (ushort)1 : name == Output.Name ? (ushort)2 : (ushort)0;
    public StdItem GetStdItem(ushort index) => index == 1 ? Material : index == 2 ? Output : null;
    public StdItem GetStdItem(string name) => GetStdItem(GetStdItemIdx(name));
    public string GetStdItemName(int index) => GetStdItem((ushort)index)?.Name;
    public int GetStdItemWeight(int index) => GetStdItem((ushort)index)?.Weight ?? 0;
    public bool CopyToUserItemFromName(string name, ref UserItem item)
    {
        if (CreationFails) return false;
        item = new UserItem { Index = GetStdItemIdx(name), MakeIndex = Interlocked.Increment(ref nextId) };
        return true;
    }
    public void AddItem(StdItem item) => throw new NotSupportedException();
    public void Clear() => throw new NotSupportedException();
    public int GetUpgrade2(int x, int a) => throw new NotSupportedException();
    public int GetUpgradeStdItem(StdItem item, UserItem userItem, ref ClientItem clientItem) => throw new NotSupportedException();
    public void RandomSetUnknownItem(StdItem item, UserItem userItem) => throw new NotSupportedException();
    public void RandomUpgradeItem(StdItem item, UserItem userItem) => throw new NotSupportedException();
    public int RealAttackSpeed(short speed) => throw new NotSupportedException();
}
