using System;
using System.Collections.Generic;
using System.Net;
using System.Security.Cryptography;
using System.Text;
using Org.BouncyCastle.Crypto;
using Org.BouncyCastle.Crypto.Agreement;
using Org.BouncyCastle.Crypto.Digests;
using Org.BouncyCastle.Crypto.Generators;
using Org.BouncyCastle.Crypto.Modes;
using Org.BouncyCastle.Crypto.Parameters;

namespace SnowFight
{
    /// This phone's key pair. A fresh one every time a connection is opened, never saved.
    public class Keys
    {
        readonly X25519PrivateKeyParameters mine; public readonly byte[] pub;
        public Keys() { mine = new X25519PrivateKeyParameters(Random(32), 0); pub = mine.GeneratePublicKey().GetEncoded(); }
        public static byte[] Random(int n) { var b = new byte[n]; using var r = RandomNumberGenerator.Create(); r.GetBytes(b); return b; }
        /// The sealed line between a phone that asks and a phone that hosts. The host picks the line's number.
        public Session Open(byte[] other, ulong id, bool host)
        {
            var secret = new byte[32]; try { var x = new X25519Agreement(); x.Init(mine); x.CalculateAgreement(new X25519PublicKeyParameters(other, 0), secret, 0); } catch (Exception e) when (e is InvalidOperationException or ArgumentException) { return null; }
            var salt = new byte[72]; Buffer.BlockCopy(host ? other : pub, 0, salt, 0, 32); Buffer.BlockCopy(host ? pub : other, 0, salt, 32, 32); for (int i = 0; i < 8; i++) salt[64 + i] = (byte)(id >> i * 8);
            var h = new HkdfBytesGenerator(new Sha256Digest()); h.Init(new HkdfParameters(secret, salt, Encoding.ASCII.GetBytes("Snow Fight friends 4"))); var k = new byte[64]; h.GenerateBytes(k, 0, 64); var ask = new KeyParameter(k, 0, 32); var answer = new KeyParameter(k, 32, 32); Array.Clear(secret, 0, 32); Array.Clear(k, 0, 64);
            return new Session(id, host ? answer : ask, host ? ask : answer);
        }
    }

    /// One friend's line: ChaCha20-Poly1305, one key each way, a counter that never repeats, and every packet is taken once.
    public class Session
    {
        public const byte Mark = 20; public const int Head = 17, Extra = Head + 16;
        public readonly ulong id; public float used; public string from = "";
        readonly KeyParameter send, read; readonly ChaCha20Poly1305 seal = new(), open = new(); readonly byte[] nonce = new byte[12], nonceIn = new byte[12]; ulong sent, top, seen;
        public Session(ulong id, KeyParameter send, KeyParameter read) { this.id = id; this.send = send; this.read = read; }

        static void Put(byte[] d, int at, ulong v) { for (int i = 0; i < 8; i++) d[at + i] = (byte)(v >> i * 8); }
        public static ulong Get(byte[] d, int at) { ulong v = 0; for (int i = 0; i < 8; i++) v |= (ulong)d[at + i] << i * 8; return v; }

        /// Writes mark, line, counter and the sealed bytes at `at`; returns how long that is.
        public int Seal(byte[] plain, int n, byte[] wire, int at)
        {
            wire[at] = Mark; Put(wire, at + 1, id); Put(wire, at + 9, ++sent); Put(nonce, 4, sent); seal.Init(true, new ParametersWithIV(send, nonce)); seal.ProcessAadBytes(wire, at, Head); int k = seal.ProcessBytes(plain, 0, n, wire, at + Head); return Head + k + seal.DoFinal(wire, at + Head + k);
        }
        /// Length of the opened packet, or -1 if it is forged, damaged, or was here before.
        public int Open(byte[] wire, int at, int n, byte[] plain)
        {
            if (n < Extra || n - Extra > plain.Length || wire[at] != Mark || Get(wire, at + 1) != id) return -1; ulong c = Get(wire, at + 9); if (c == 0 || c <= top && (top - c >= 64 || (seen >> (int)(top - c) & 1) != 0)) return -1;
            try { Put(nonceIn, 4, c); open.Init(false, new ParametersWithIV(read, nonceIn)); open.ProcessAadBytes(wire, at, Head); int k = open.ProcessBytes(wire, at + Head, n - Head, plain, 0); k += open.DoFinal(plain, k); if (c > top) { ulong by = c - top; seen = by >= 64 ? 1 : seen << (int)by | 1; top = c; } else seen |= 1ul << (int)(top - c); return k; }
            catch (CryptoException) { return -1; }
        }
    }

    /// Names other people will read: rude words in English, Hindi and Hinglish become "Player".
    public static class Names
    {
        static readonly string[] Inside = { "fuck", "bullshit", "shithead", "bitch", "cunt", "nigg", "faggot", "whore", "slut", "pornhub", "penis", "vagina", "pussy", "dildo", "rapist", "hitler", "asshole", "bastard", "motherf", "madarchod", "madarcod", "maderchod", "behenchod", "bhenchod", "banchod", "benchod", "bhosd", "bosdi", "chutiy", "chutia", "chodu", "gaandu", "gandu", "lavde", "lawde", "lauda", "loda", "lund", "randi", "harami", "kutiya", "jhaatu", "jhatu", "tatti",
            "चूत", "चुत", "मादर", "बहनचोद", "भोसड", "गांड", "गाँड", "लंड", "लौड", "लौड़", "रंडी", "रण्डी", "हराम", "कुतिया", "झाट", "झांट" };
        static readonly string[] Whole = { "ass", "sex", "shit", "porn", "nazi", "fuk", "cum", "dick", "cock", "tits", "rape", "fag", "kkk", "mc", "bc", "mkc", "bkl", "bsdk", "gand", "gaand", "chut", "choot", "isis" }, Fine = { "blunder", "plund", "slund", "lundi", "brandi", "grandi", "paloda" };
        public static bool Rude(string s)
        {
            var b = new StringBuilder(); foreach (char c in s.ToLowerInvariant()) { char x = c switch { '0' => 'o', '1' or '!' or '|' => 'i', '3' => 'e', '4' or '@' => 'a', '5' or '$' => 's', '7' => 't', _ => c }; if (x is >= 'a' and <= 'z' || x > 127) b.Append(x); }
            var all = b.ToString(); b.Clear(); for (int i = 0; i < all.Length; i++) if (i < 1 || all[i] != all[i - 1]) b.Append(all[i]); var once = b.ToString(); foreach (var w in Whole) if (all == w) return true;
            foreach (var w in Fine) if (all.Contains(w)) return false; foreach (var w in Inside) if (all.Contains(w) || once.Contains(w)) return true; return false;
        }
    }

    /// Switches for testing on a computer. An Android app must not take orders from whoever starts it, so there they do not exist.
    public static class Switches
    {
#if UNITY_ANDROID && !UNITY_EDITOR
        public static readonly string[] All = new string[0];
#else
        public static readonly string[] All = Environment.GetCommandLineArgs();
#endif
        public static bool On(string s) => Array.IndexOf(All, s) >= 0;
    }
}
