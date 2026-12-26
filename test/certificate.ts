// A certificate for "localhost", made on the spot for a pretend https line: so no key has to lie in the project. Nobody
// trusts it, except who is told to.
import { createSign, generateKeyPairSync } from 'node:crypto';

const der = (tag: number, ...parts: Uint8Array[]): Buffer => {
  const body = Buffer.concat(parts);
  const size = body.length < 128 ? [body.length] : body.length < 256 ? [0x81, body.length] : [0x82, body.length >> 8, body.length & 255];
  return Buffer.concat([Buffer.from([tag, ...size]), body]);
};
const list = (...parts: Uint8Array[]) => der(0x30, ...parts);
const words = (text: string, tag: number) => der(tag, Buffer.from(text, 'latin1'));
/** What each thing is called in a certificate, already as bytes. */
const [SIGNED, NAME, FOR, OWN] = ['2a8648ce3d040302', '550403', '551d11', '551d13'].map((hex) => der(0x06, Buffer.from(hex, 'hex')));
const when = (days: number) => words(new Date(Date.now() + days * 86_400_000).toISOString().replace(/[-:T]|\.\d+/g, '').slice(2), 0x17);

export function certificate(): { key: string; cert: string } {
  const { privateKey, publicKey } = generateKeyPairSync('ec', { namedCurve: 'P-256' });
  const name = list(der(0x31, list(NAME!, words('Chrysty test', 0x0c))));
  const what = list(
    der(0xa0, der(0x02, Buffer.from([2]))), der(0x02, Buffer.from([1])), list(SIGNED!), name, list(when(-1), when(2)), name,
    publicKey.export({ type: 'spki', format: 'der' }),
    der(0xa3, list(
      list(OWN!, der(0x01, Buffer.from([255])), der(0x04, list(der(0x01, Buffer.from([255]))))),
      list(FOR!, der(0x04, list(words('localhost', 0x82), der(0x87, Buffer.from([127, 0, 0, 1]))))),
    )),
  );
  const whole = list(what, list(SIGNED!), der(0x03, Buffer.from([0]), createSign('SHA256').update(what).sign(privateKey)));
  return {
    key: privateKey.export({ type: 'pkcs8', format: 'pem' }).toString(),
    cert: `-----BEGIN CERTIFICATE-----\n${whole.toString('base64').replace(/.{64}(?=.)/g, '$&\n')}\n-----END CERTIFICATE-----\n`,
  };
}
