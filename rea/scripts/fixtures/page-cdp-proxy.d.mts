export interface PageCdpProxy {
  readonly endpoint: string;
  disconnectClients(): void;
  close(): Promise<void>;
}

/** Start the page-scoped proxy in front of the verifier's loopback Chrome. */
export function startPageCdpProxy(
  devToolsEndpoint: string,
): Promise<PageCdpProxy>;
