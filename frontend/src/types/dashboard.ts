export type DayForecast={date:string;forecast:number;model:string};
export type Inventory={item_id:number;on_hand:number;as_of_date:string;source:'simulation'|'api'};
export type Suggestion={item_id:number;order_qty:number;reason:string;lead_time_days:number;target_stock:number};
export type PolicyDay={date:string;on_hand:number;order_qty:number;stockout:number};
export type PolicyResult={name:string;stockoutRate:number;averageInventory:number;orderCount:number;timeline:PolicyDay[]};
export type DashboardData={itemId:number;asOfDate:string;model:string;forecast:DayForecast[];inventory:Inventory;suggestion:Suggestion;policies:PolicyResult[];source:'mock'|'api'};
