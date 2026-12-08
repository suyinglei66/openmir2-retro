using OpenMir2;
using OpenMir2.Packets.ClientPackets;
using System.Security.Cryptography;
using SystemModule.Actors;
using SystemModule.SubSystem;

namespace ScriptSystem
{
    /// <summary>
    /// 雷霆三合一：只消耗背包中的三件同名装备，成功后生成一件指定成品。
    /// 本方法必须从原有玩家消息处理线程调用，与交易、存仓等操作保持相同调度顺序。
    /// </summary>
    public static class EquipmentFusion
    {
        /// <summary>每次独立合成的成功率，取值为百分比；失败消耗全部三件材料。</summary>
        public const int SuccessPercent = 10;

        public static bool TryFuse(IPlayerActor player, IItemSystem items, string materialName,
            string resultName, int goldCost, out string message, Func<int, int> nextRoll = null)
        {
            message = "合成配置错误，本次没有扣除材料。";
            if (goldCost < 0 || string.IsNullOrWhiteSpace(materialName) ||
                string.IsNullOrWhiteSpace(resultName))
            {
                return false;
            }

            // 与同一玩家的重复合成请求互斥；材料检查和扣发之间不经过异步调用。
            lock (player.ItemList)
            {
                if (player.Death || player.Ghost || player.Dealing || player.BoEmergencyClose)
                {
                    message = "当前状态无法合成，请结束交易并确认角色存活。";
                    return false;
                }

                ushort materialIndex = items.GetStdItemIdx(materialName);
                ushort resultIndex = items.GetStdItemIdx(resultName);
                if (materialIndex == 0 || resultIndex == 0 || materialIndex == resultIndex)
                {
                    return false;
                }

                var material = items.GetStdItem(materialIndex);
                var result = items.GetStdItem(resultIndex);
                // 仅接受装备，禁止把药品、金币或叠加道具当作三件装备。
                if (material == null || result == null || material.StdMode != result.StdMode ||
                    !IsEquipment(material.StdMode) || material.OverlapItem != 0 || result.OverlapItem != 0)
                {
                    return false;
                }

                var consumed = player.ItemList.Where(item => item.Index == materialIndex).Take(3).ToArray();
                if (consumed.Length != 3 || consumed.Select(item => item.MakeIndex).Distinct().Count() != 3 ||
                    consumed.Any(item => item.MakeIndex <= 0))
                {
                    message = $"背包中需要三件{materialName}，穿戴和仓库中的装备不计入。";
                    return false;
                }

                if (player.Gold < goldCost)
                {
                    message = $"金币不足，需要{goldCost}金币。";
                    return false;
                }

                // 先按扣三加一后的状态检查，满背包也能正常合成，不把成品丢在地上。
                if (player.ItemList.Count - 3 + 1 > Grobal2.MaxBagItem)
                {
                    message = "背包空间不足，本次没有扣除材料。";
                    return false;
                }
                int oldWeight = player.ItemList.Sum(item => items.GetStdItemWeight(item.Index));
                int newWeight = oldWeight - material.Weight * 3 + result.Weight;
                if (newWeight > ushort.MaxValue ||
                    (newWeight > player.WAbil.MaxWeight && newWeight > oldWeight))
                {
                    message = "合成后的装备会超出负重，本次没有扣除材料。";
                    return false;
                }

                // 成品创建或数据库配置失败时，三件材料和金币全部保留。
                var output = new UserItem();
                if (!items.CopyToUserItemFromName(resultName, ref output) || output == null ||
                    output.Index != resultIndex || output.MakeIndex <= 0 ||
                    player.ItemList.Any(item => item.MakeIndex == output.MakeIndex))
                {
                    message = "无法生成成品，本次没有扣除材料，请检查物品数据库。";
                    return false;
                }

                int roll = (nextRoll ?? RandomNumberGenerator.GetInt32)(100);
                if (roll < 0 || roll >= 100)
                {
                    message = "合成随机数异常，本次没有扣除材料。";
                    return false;
                }
                bool succeeded = roll < SuccessPercent;

                foreach (var item in consumed)
                {
                    player.ItemList.Remove(item);
                }
                if (succeeded)
                {
                    player.ItemList.Add(output);
                }
                player.Gold -= goldCost;
                player.WAbil.Weight = (ushort)(succeeded ? newWeight : oldWeight - material.Weight * 3);

                // 状态提交后再同步客户端；网络发送失败不得回滚并再次发奖。
                foreach (var item in consumed)
                {
                    player.SendDelItems(item);
                }
                if (succeeded)
                {
                    player.SendAddItem(output);
                }
                if (goldCost != 0)
                {
                    player.GoldChanged();
                }
                player.SendUpdateMsg(Messages.RM_WEIGHTCHANGED, 0, 0, 0, 0, "");
                message = succeeded ? $"合成成功，获得{resultName}。" : $"合成失败，三件{materialName}已消耗。";
                return succeeded;
            }
        }

        private static bool IsEquipment(byte stdMode) =>
            stdMode is 5 or 6 or 10 or 11 or 15 or 19 or 20 or 21 or 22 or 23 or 24 or 26 or 52 or 54;
    }
}
