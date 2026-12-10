import type { DashboardData, DayForecast, PolicyResult } from '../types/dashboard';

export const products = [
  { id: 1, name: 'Item 1', category: 'Đồ gia dụng', sku: 'SS-001' },
  { id: 2, name: 'Item 2', category: 'Đồ gia dụng', sku: 'SS-002' },
  { id: 3, name: 'Item 3', category: 'Thực phẩm', sku: 'SS-003' },
  { id: 4, name: 'Item 4', category: 'Thực phẩm', sku: 'SS-004' },
  { id: 5, name: 'Item 5', category: 'Điện tử', sku: 'SS-005' },
  { id: 6, name: 'Item 6', category: 'Điện tử', sku: 'SS-006' },
  { id: 7, name: 'Item 7', category: 'Đồ gia dụng', sku: 'SS-007' },
  { id: 8, name: 'Item 8', category: 'Thực phẩm', sku: 'SS-008' },
  { id: 9, name: 'Item 9', category: 'Điện tử', sku: 'SS-009' },
  { id: 10, name: 'Item 10', category: 'Đồ gia dụng', sku: 'SS-010' },
];

const demandByItem: Record<number, number[]> = {
  1: [41, 45, 39, 53, 58, 48, 44],
  2: [32, 36, 35, 41, 46, 40, 38],
  3: [63, 59, 67, 71, 75, 69, 66],
  4: [24, 28, 31, 29, 35, 33, 30],
  5: [18, 21, 20, 23, 27, 24, 22],
  6: [54, 50, 57, 62, 65, 60, 56],
  7: [36, 38, 34, 42, 45, 43, 39],
  8: [72, 68, 74, 81, 85, 77, 73],
  9: [15, 18, 17, 21, 24, 22, 20],
  10: [47, 44, 51, 56, 59, 53, 49],
};

const LEAD_TIME_DAYS = 2;
const SAFETY_STOCK = 30;

export function makeMock(itemId: number): DashboardData {
  const today = new Date();
  const forecast: DayForecast[] = (demandByItem[itemId] ?? demandByItem[1]).map((value, index) => {
    const forecastDate = new Date(today);
    forecastDate.setDate(today.getDate() + index + 1);
    return {
      date: forecastDate.toISOString().slice(0, 10),
      forecast: value,
      model: 'Seasonal Naive (demo)',
    };
  });
  const onHand = 210 + (itemId % 5) * 27;
  const leadTimeDemand = forecast.slice(0, LEAD_TIME_DAYS).reduce((sum, day) => sum + day.forecast, 0);
  const targetStock = leadTimeDemand + SAFETY_STOCK;
  const orderQuantity = Math.max(0, targetStock - onHand);

  return {
    itemId,
    asOfDate: today.toISOString().slice(0, 10),
    model: 'Seasonal Naive (demo)',
    forecast,
    inventory: {
      item_id: itemId,
      on_hand: onHand,
      as_of_date: today.toISOString().slice(0, 10),
      source: 'simulation',
    },
    suggestion: {
      item_id: itemId,
      order_qty: orderQuantity,
      reason: `Nhu cầu dự báo ${LEAD_TIME_DAYS} ngày + tồn an toàn ${SAFETY_STOCK} − tồn hiện tại`,
      lead_time_days: LEAD_TIME_DAYS,
      target_stock: targetStock,
    },
    policies: simulatePolicies(forecast, onHand),
    source: 'mock',
  };
}

export function simulatePolicies(forecast: DayForecast[], initialStock: number): PolicyResult[] {
  const fixedThreshold = 100;
  const fixedOrderQuantity = 150;
  const demandTotal = forecast.reduce((sum, day) => sum + day.forecast, 0);

  const simulate = (name: string, forecastBased: boolean): PolicyResult => {
    let stock = initialStock;
    let lostSales = 0;
    let inventoryTotal = 0;
    let orderCount = 0;
    const arrivals = new Map<number, number>();
    const timeline = forecast.map((day, dayIndex) => {
      stock += arrivals.get(dayIndex) ?? 0;

      const pendingOrders = [...arrivals.entries()]
        .filter(([arrivalDay]) => arrivalDay > dayIndex)
        .reduce((sum, [, quantity]) => sum + quantity, 0);
      const inventoryPosition = stock + pendingOrders;
      const nearTermDemand = forecast
        .slice(dayIndex, dayIndex + LEAD_TIME_DAYS)
        .reduce((sum, futureDay) => sum + futureDay.forecast, 0);
      const reorderThreshold = forecastBased ? nearTermDemand + SAFETY_STOCK : fixedThreshold;
      const orderQuantity = inventoryPosition < reorderThreshold
        ? (forecastBased ? reorderThreshold - inventoryPosition : fixedOrderQuantity)
        : 0;

      if (orderQuantity > 0) {
        orderCount += 1;
        const arrivalDay = dayIndex + LEAD_TIME_DAYS;
        arrivals.set(arrivalDay, (arrivals.get(arrivalDay) ?? 0) + orderQuantity);
      }

      const stockout = Math.max(0, day.forecast - stock);
      stock = Math.max(0, stock - day.forecast);
      lostSales += stockout;
      inventoryTotal += stock;

      return { date: day.date, on_hand: stock, order_qty: orderQuantity, stockout };
    });

    return {
      name,
      stockoutRate: demandTotal > 0 ? lostSales / demandTotal : 0,
      averageInventory: forecast.length > 0 ? inventoryTotal / forecast.length : 0,
      orderCount,
      timeline,
    };
  };

  return [simulate('Ngưỡng cố định', false), simulate('Dựa trên dự báo', true)];
}
