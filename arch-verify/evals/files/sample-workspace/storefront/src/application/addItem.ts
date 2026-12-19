import { Cart } from '../domain/cart';
export const addItem = (c: Cart, i: string) => c.items.push(i);
