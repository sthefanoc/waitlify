export interface Price {
  currency: string;
  amount: number;
}

export function money({ currency, amount }: Price) {
  return new Intl.NumberFormat('en', {
    style: 'currency',
    currency,
    currencyDisplay: 'code',
  }).format(amount / (currency === 'jpy' ? 1 : 100));
}

export function redirect(url: string) {
  if (!url.startsWith('https://checkout.stripe.com/')) throw new Error();
  location.assign(url);
}
