/* 抽船核心逻辑：浏览器里挂到 window.RollCore，Node 里可直接 require。 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.RollCore = factory();
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  function toSet(value) {
    if (value == null) return null;
    if (value instanceof Set) return value;
    return new Set(Array.isArray(value) ? value : [value]);
  }

  /**
   * 按筛选条件过滤舰船。
   * filters.levels / filters.types / filters.categories 传 null/undefined 表示不限；传空数组表示一个都没选。
   * filters.f / filters.radar 取 'any' | 'yes' | 'no'。
   */
  function filterShips(ships, filters) {
    if (!Array.isArray(ships)) return [];
    const f = filters || {};
    const levels = toSet(f.levels);
    const types = toSet(f.types);
    const categories = toSet(f.categories);

    if (levels && levels.size === 0) return [];
    if (types && types.size === 0) return [];
    if (categories && categories.size === 0) return [];

    return ships.filter((ship) => {
      if (!ship) return false;
      if (levels && !levels.has(ship.level)) return false;
      if (types && !types.has(ship.type)) return false;
      if (categories && !categories.has(ship.category)) return false;

      if (f.f === "yes" && !ship.hasF) return false;
      if (f.f === "no" && ship.hasF) return false;
      if (f.radar === "yes" && !ship.hasRadar) return false;
      if (f.radar === "no" && ship.hasRadar) return false;

      return true;
    });
  }

  /** 从池子里取一个等概率下标；空池返回 -1。randomFn 可注入用于测试。 */
  function pickIndex(poolLength, randomFn) {
    const length = Number(poolLength);
    if (!Number.isInteger(length) || length <= 0) return -1;

    const r = typeof randomFn === "function" ? Number(randomFn()) : Math.random();
    const safe = Number.isFinite(r) ? Math.min(Math.max(r, 0), 0.9999999999999999) : 0;
    return Math.floor(safe * length);
  }

  /**
   * 随机组成一套舰长加点：在不重复的前提下，先找出能到达的最高总点数
   * （不超过 pointLimit），再随机抽取一个能达到该点数的技能子集。
   *
   * 技能只需提供正整数的 cost；随机顺序使用 randomFn，便于测试注入。
   * 当前游戏最多 21 点，这里把位集上限限制在 24 点内。
   */
  function randomSkillBuild(skills, pointLimit, randomFn) {
    const limit = Math.max(0, Math.min(24, Math.floor(Number(pointLimit) || 0)));
    const rand = typeof randomFn === "function" ? randomFn : Math.random;
    const usable = (Array.isArray(skills) ? skills : []).filter((skill) => {
      const cost = Number(skill && skill.cost);
      return Number.isInteger(cost) && cost > 0 && cost <= limit;
    });

    const mask = (1 << (limit + 1)) - 1;
    let reachable = 1;
    for (const skill of usable) {
      reachable = (reachable | (reachable << skill.cost)) & mask;
    }

    let maxPoints = 0;
    for (let points = limit; points >= 0; points -= 1) {
      if (reachable & (1 << points)) {
        maxPoints = points;
        break;
      }
    }

    // 随机顺序 + 后缀可达表，保证随机选择始终还能补齐到 maxPoints。
    const order = usable.slice();
    for (let i = order.length - 1; i > 0; i -= 1) {
      const j = pickIndex(i + 1, rand);
      const temp = order[i];
      order[i] = order[j];
      order[j] = temp;
    }

    const suffix = new Array(order.length + 1).fill(0);
    suffix[order.length] = 1;
    for (let i = order.length - 1; i >= 0; i -= 1) {
      suffix[i] = (suffix[i + 1] | (suffix[i + 1] << order[i].cost)) & mask;
    }

    let remaining = maxPoints;
    const chosen = [];
    for (let i = 0; i < order.length; i += 1) {
      const skill = order[i];
      const cost = skill.cost;
      const canInclude =
        remaining >= cost && Boolean(suffix[i + 1] & (1 << (remaining - cost)));
      const canExclude = Boolean(suffix[i + 1] & (1 << remaining));
      if (!canInclude && !canExclude) continue;

      const roll = Number(rand());
      const coin = Number.isFinite(roll) ? roll : 0;
      if (canInclude && (!canExclude || coin < 0.5)) {
        chosen.push(skill);
        remaining -= cost;
      }
    }

    return { skills: chosen, points: maxPoints, limit };
  }

  return { filterShips, pickIndex, randomSkillBuild };
});
