using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Windows.Forms;

namespace NovaGx9
{
    static class T
    {
        /// <summary>Physical pixels per 96-DPI design unit (1.0 at 100%, 1.5 at 150%).</summary>
        public static float DpiScale = 1f;
        /// <summary>True once the main window has been scaled; runtime resizes must use U().</summary>
        public static bool Scaled;

        public static int Px(int v)
        {
            return (int)Math.Round(v * DpiScale);
        }

        public static int U(int v)
        {
            return Scaled ? Px(v) : v;
        }

        public static int Q(int v)
        {
            return Scaled ? Px(v) : v;
        }

        public static readonly Color HeaderTop = Color.FromArgb(13, 42, 51);
        public static readonly Color HeaderBottom = Color.FromArgb(23, 78, 88);
        public static readonly Color Accent = Color.FromArgb(20, 125, 116);
        public static readonly Color AccentDark = Color.FromArgb(13, 99, 92);
        public static readonly Color Gold = Color.FromArgb(232, 176, 75);
        public static readonly Color Bg = Color.FromArgb(243, 245, 249);
        public static readonly Color SidebarBg = Color.White;
        public static readonly Color CardBorder = Color.FromArgb(226, 232, 240);
        public static readonly Color Text = Color.FromArgb(27, 42, 51);
        public static readonly Color Text2 = Color.FromArgb(64, 82, 94);
        public static readonly Color Muted = Color.FromArgb(104, 122, 134);
        public static readonly Color Success = Color.FromArgb(15, 118, 110);
        public static readonly Color SuccessBg = Color.FromArgb(232, 247, 241);
        public static readonly Color Danger = Color.FromArgb(180, 35, 24);
        public static readonly Color DangerBg = Color.FromArgb(253, 236, 234);
        public static readonly Color WarnBg = Color.FromArgb(255, 247, 230);
        public static readonly Color WarnBorder = Color.FromArgb(245, 208, 133);
        public static readonly Color WarnText = Color.FromArgb(146, 94, 12);
        public static readonly Color InfoBg = Color.FromArgb(235, 244, 252);
        public static readonly Color InfoBorder = Color.FromArgb(176, 207, 236);
        public static readonly Color InfoText = Color.FromArgb(35, 87, 137);

        public const string FontFamily = "Microsoft YaHei UI";

        public static Font F(float size, FontStyle style)
        {
            return new Font(FontFamily, size, style, GraphicsUnit.Point);
        }

        public static readonly Font FTiny = F(8.25f, FontStyle.Regular);
        public static readonly Font FSmall = F(9f, FontStyle.Regular);
        public static readonly Font FSmallBold = F(9f, FontStyle.Bold);
        public static readonly Font FBody = F(10f, FontStyle.Regular);
        public static readonly Font FBodyBold = F(10f, FontStyle.Bold);
        public static readonly Font FH2 = F(12f, FontStyle.Bold);
        public static readonly Font FH3 = F(11f, FontStyle.Bold);
        public static readonly Font FTitle = F(20.5f, FontStyle.Bold);
        public static readonly Font FStep = F(9f, FontStyle.Bold);
        public static readonly Font FBtn = F(10f, FontStyle.Bold);
        public static readonly Font FMono = new Font("Consolas", 9.5f);

        public static GraphicsPath Round(Rectangle r, int radius)
        {
            int d = Math.Max(1, radius * 2);
            GraphicsPath p = new GraphicsPath();
            if (radius <= 0)
            {
                p.AddRectangle(r);
                return p;
            }
            p.AddArc(r.X, r.Y, d, d, 180, 90);
            p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90);
            p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
            p.CloseFigure();
            return p;
        }

        public static int MeasureHeight(string text, Font font, int width)
        {
            if (string.IsNullOrEmpty(text)) return 0;
            Size s = TextRenderer.MeasureText(text, font, new Size(width, int.MaxValue),
                TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix | TextFormatFlags.TextBoxControl);
            return (int)Math.Round(Math.Max(s.Height, font.Height) / DpiScale);
        }

        public static int MeasureWidth(string text, Font font)
        {
            Size s = TextRenderer.MeasureText(text, font, new Size(int.MaxValue, int.MaxValue),
                TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine);
            return (int)Math.Round(s.Width / DpiScale);
        }

        public static Color BgOf(Control c)
        {
            Control p = c;
            while (p != null)
            {
                if (p.BackColor != Color.Transparent) return p.BackColor;
                p = p.Parent;
            }
            return Color.White;
        }

        public static void DrawText(Graphics g, string text, Font font, Color color, Rectangle rect,
            TextFormatFlags flags)
        {
            TextRenderer.DrawText(g, text, font, rect, color, flags);
        }
    }

    class RButton : Button
    {
        public Color Normal = T.Accent;
        public Color Hover = T.AccentDark;
        public Color Down = T.AccentDark;
        public Color Border = Color.Empty;
        public int Radius = 8;
        bool isHover;
        bool isDown;

        public RButton()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            Font = T.FBtn;
            ForeColor = Color.White;
            BackColor = Normal;
            Cursor = Cursors.Hand;
            Height = 42;
            TabStop = false;
            Radius = T.Px(8);
        }

        protected override void OnMouseEnter(EventArgs e) { isHover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { isHover = false; isDown = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs e) { isDown = true; Invalidate(); base.OnMouseDown(e); }
        protected override void OnMouseUp(MouseEventArgs e) { isDown = false; Invalidate(); base.OnMouseUp(e); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }
        protected override void OnTextChanged(EventArgs e) { Invalidate(); base.OnTextChanged(e); }

        protected override void OnPaint(PaintEventArgs pe)
        {
            Graphics g = pe.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (SolidBrush bg = new SolidBrush(T.BgOf(Parent)))
            {
                g.FillRectangle(bg, ClientRectangle);
            }
            Rectangle r = new Rectangle(0, 0, Width - 1, Height - 1);
            Color fill = !Enabled ? Color.FromArgb(226, 232, 240) : (isDown ? Down : (isHover ? Hover : Normal));
            using (GraphicsPath path = T.Round(r, Radius))
            using (SolidBrush brush = new SolidBrush(fill))
            {
                g.FillPath(brush, path);
                if (Border != Color.Empty)
                {
                    using (Pen pen = new Pen(Border, Math.Max(1f, T.DpiScale)))
                    {
                        g.DrawPath(pen, path);
                    }
                }
            }
            Color textColor = Enabled ? ForeColor : Color.FromArgb(100, 116, 139);
            TextRenderer.DrawText(g, Text, Font, r, textColor,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
        }
    }

    class LinkButton : Button
    {
        public Color LinkColor = T.Accent;
        public Color FillColor = Color.Empty;
        public Color HoverFill = Color.Empty;
        public Color HoverText = Color.Empty;
        public bool Pill = false;
        public bool Underline = true;
        bool hover;

        public LinkButton()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            FlatStyle = FlatStyle.Flat;
            FlatAppearance.BorderSize = 0;
            Font = T.FBody;
            Cursor = Cursors.Hand;
            TabStop = false;
            ForeColor = LinkColor;
            BackColor = Color.White;
            UseVisualStyleBackColor = false;
        }

        protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { hover = false; Invalidate(); base.OnMouseLeave(e); }
        public void ForceHover(bool value) { hover = value; Invalidate(); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }
        protected override void OnTextChanged(EventArgs e) { Invalidate(); base.OnTextChanged(e); }

        protected override void OnResize(EventArgs e)
        {
            base.OnResize(e);
            if (Pill && Width > 2 && Height > 2)
            {
                using (GraphicsPath path = T.Round(new Rectangle(0, 0, Width - 1, Height - 1), T.Px(8)))
                {
                    Region = new Region(path);
                }
            }
            else
            {
                Region = null;
            }
        }

        protected override void OnPaint(PaintEventArgs pe)
        {
            Graphics g = pe.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            Color back = FillColor == Color.Empty ? T.BgOf(Parent) : FillColor;
            Color fill = (hover && HoverFill != Color.Empty) ? HoverFill : back;
            Rectangle r = new Rectangle(0, 0, Width - 1, Height - 1);
            if (Pill)
            {
                using (GraphicsPath path = T.Round(r, T.Px(8)))
                using (SolidBrush b = new SolidBrush(fill))
                {
                    g.FillPath(b, path);
                }
            }
            else
            {
                using (SolidBrush b = new SolidBrush(fill))
                {
                    g.FillRectangle(b, ClientRectangle);
                }
            }

            Color text = (hover && HoverText != Color.Empty) ? HoverText : ForeColor;
            TextRenderer.DrawText(g, Text, Font, ClientRectangle, text,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);

            if (!Pill && Underline && hover)
            {
                Size s = TextRenderer.MeasureText(Text, Font);
                int y = ClientRectangle.Bottom - T.Px(3);
                using (Pen p = new Pen(LinkColor, Math.Max(1f, T.DpiScale)))
                {
                    g.DrawLine(p, (Width - s.Width) / 2, y, (Width + s.Width) / 2, y);
                }
            }
        }
    }

    class CardPanel : Panel
    {
        public Color BorderColor = T.CardBorder;
        public Color FillColor = Color.White;
        public int Radius = 10;
        public Color Stripe = Color.Empty;
        public float BorderWidth = 1f;
        public bool Shadow = true;

        public CardPanel()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            BackColor = FillColor;
            Radius = T.Px(10);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (SolidBrush bg = new SolidBrush(T.BgOf(Parent)))
            {
                g.FillRectangle(bg, ClientRectangle);
            }
            int sh = (Shadow && Height > 24) ? T.Px(3) : 0;
            Rectangle r = new Rectangle(0, 0, Width - 1, Math.Max(4, Height - 1 - sh));
            if (sh > 0)
            {
                // 底部 3px 的柔和投影，让卡片从背景上轻微浮起。
                Rectangle sr = new Rectangle(T.Px(2), T.Px(2), Math.Max(2, Width - 1 - T.Px(4)), Math.Max(4, Height - 3));
                using (GraphicsPath sp = T.Round(sr, Radius))
                using (SolidBrush sb = new SolidBrush(Color.FromArgb(18, 15, 23, 42)))
                {
                    g.FillPath(sb, sp);
                }
            }
            using (GraphicsPath path = T.Round(r, Radius))
            {
                using (SolidBrush b = new SolidBrush(FillColor)) g.FillPath(b, path);
                if (Stripe != Color.Empty)
                {
                    GraphicsPath clip = (GraphicsPath)path.Clone();
                    g.SetClip(clip);
                    using (SolidBrush sb = new SolidBrush(Stripe)) g.FillRectangle(sb, 0, 0, T.Px(4), r.Height);
                    g.ResetClip();
                    clip.Dispose();
                }
                if (BorderColor != Color.Empty)
                {
                    using (Pen p = new Pen(BorderColor, Math.Max(1f, BorderWidth * T.DpiScale)))
                    {
                        g.DrawPath(p, path);
                    }
                }
            }
        }
    }

    class Chip : Control
    {
        public Color ChipBack = Color.FromArgb(31, 41, 55);
        public Color ChipText = Color.FromArgb(253, 230, 138);
        public int Radius = 5;

        public Chip(string text)
        {
            Text = text;
            Font = T.FSmallBold;
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw |
                     ControlStyles.SupportsTransparentBackColor, true);
            Height = 24;
            Width = T.MeasureWidth(text, Font) + 18;
            BackColor = Color.Transparent;
            Radius = T.Px(5);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (SolidBrush bg = new SolidBrush(T.BgOf(Parent)))
            {
                g.FillRectangle(bg, ClientRectangle);
            }
            using (GraphicsPath p = T.Round(new Rectangle(0, 0, Width - 1, Height - 1), Radius))
            using (SolidBrush b = new SolidBrush(ChipBack))
            {
                g.FillPath(b, p);
            }
            TextRenderer.DrawText(g, Text, Font, ClientRectangle, ChipText,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
        }
    }

    class StepSidebar : Control
    {
        public string[] Items = new string[0];
        public int Current = 0;
        public int Completed = -1;
        public Color BgColor = Color.White;

        public StepSidebar()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            BackColor = BgColor;
        }

        public void SetItems(string[] items, int current)
        {
            Items = items;
            Current = current;
            Invalidate();
        }

        public float ItemScale
        {
            get { return Math.Min(Height / 518f, T.DpiScale); }
        }

        public int ItemTop
        {
            get { return (int)Math.Round(48 * ItemScale); }
        }

        public int ItemHeightNow
        {
            get
            {
                int h = Items.Length > 9 ? 44 : 50;
                return (int)Math.Round(h * ItemScale);
            }
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.Clear(BgColor);

            float s = ItemScale;
            int left = (int)Math.Round(26 * s);
            int top = (int)Math.Round(18 * s);
            int itemHeight = ItemHeightNow;

            TextRenderer.DrawText(g, "安装流程", T.FSmallBold,
                new Rectangle(left, top, Width - left * 2, (int)Math.Round(20 * s)),
                Color.FromArgb(130, 148, 162), TextFormatFlags.NoPrefix);
            if (Items.Length > 0)
            {
                string cnt = (Math.Min(Current + 1, Items.Length)) + " / " + Items.Length;
                TextRenderer.DrawText(g, cnt, T.FSmallBold,
                    new Rectangle(left, top, Width - left * 2, (int)Math.Round(20 * s)),
                    T.Accent, TextFormatFlags.Right | TextFormatFlags.NoPrefix);
            }
            top += (int)Math.Round(30 * s);

            int cx = left + (int)Math.Round(15 * s);
            int circleD = (int)Math.Round(26 * s);
            for (int i = 0; i < Items.Length; i++)
            {
                int y = top + i * itemHeight;
                bool done = i < Current;
                bool current = i == Current;

                if (current)
                {
                    int hx = left - (int)Math.Round(8 * s);
                    Rectangle hr = new Rectangle(hx, y - (int)Math.Round(5 * s),
                        Math.Max(8, Width - hx - (int)Math.Round(10 * s)),
                        itemHeight - (int)Math.Round(4 * s));
                    using (GraphicsPath hp = T.Round(hr, (int)Math.Round(10 * s)))
                    using (SolidBrush hb = new SolidBrush(Color.FromArgb(233, 247, 245)))
                    {
                        g.FillPath(hb, hp);
                    }
                }

                if (i < Items.Length - 1)
                {
                    using (Pen pen = new Pen(done ? T.Accent : Color.FromArgb(226, 232, 240), Math.Max(1f, 2f * T.DpiScale)))
                    {
                        g.DrawLine(pen, cx, y + circleD + (int)Math.Round(4 * s), cx, y + itemHeight);
                    }
                }

                Rectangle circle = new Rectangle(cx - circleD / 2, y, circleD, circleD);
                if (done)
                {
                    using (SolidBrush b = new SolidBrush(T.Accent)) g.FillEllipse(b, circle);
                    TextRenderer.DrawText(g, "✓", T.FSmallBold, circle, Color.White,
                        TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
                }
                else if (current)
                {
                    using (SolidBrush b = new SolidBrush(Color.FromArgb(232, 247, 241))) g.FillEllipse(b, circle);
                    using (Pen p = new Pen(T.Accent, Math.Max(1f, 2f * T.DpiScale))) g.DrawEllipse(p, circle);
                    TextRenderer.DrawText(g, (i + 1).ToString(), T.FStep, circle, T.Accent,
                        TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
                }
                else
                {
                    using (SolidBrush b = new SolidBrush(Color.FromArgb(241, 245, 249))) g.FillEllipse(b, circle);
                    TextRenderer.DrawText(g, (i + 1).ToString(), T.FStep, circle, Color.FromArgb(130, 148, 162),
                        TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
                }

                Color tc = current ? T.Text : (done ? Color.FromArgb(51, 65, 85) : Color.FromArgb(130, 148, 162));
                Font tf = current ? T.FBodyBold : T.FBody;
                TextRenderer.DrawText(g, Items[i], tf,
                    new Rectangle(cx + (int)Math.Round(20 * s), y + (int)Math.Round(3 * s),
                        Width - cx - (int)Math.Round(30 * s), (int)Math.Round(24 * s)),
                    tc, TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
            }
            using (Pen p = new Pen(Color.FromArgb(236, 241, 246), Math.Max(1f, T.DpiScale)))
            {
                g.DrawLine(p, Width - 1, 0, Width - 1, Height);
            }
        }
    }

    class Pill : Control
    {
        public Color PillBack = T.SuccessBg;
        public Color PillText = T.Success;
        public Color PillBorder = Color.Empty;

        public void Set(string text, Color back, Color fore)
        {
            Text = text;
            PillBack = back;
            PillText = fore;
            Width = T.U(T.MeasureWidth(text, T.FSmallBold) + 20);
            Height = T.U(24);
            Invalidate();
        }

        public Pill()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw |
                     ControlStyles.SupportsTransparentBackColor, true);
            Font = T.FSmallBold;
            BackColor = Color.Transparent;
            Width = 70;
            Height = 24;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            using (SolidBrush bg = new SolidBrush(T.BgOf(Parent)))
            {
                g.FillRectangle(bg, ClientRectangle);
            }
            using (GraphicsPath p = T.Round(new Rectangle(0, 0, Width - 1, Height - 1), T.Px(12)))
            using (SolidBrush b = new SolidBrush(PillBack))
            {
                g.FillPath(b, p);
            }
            TextRenderer.DrawText(g, Text, Font, ClientRectangle, PillText,
                TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix);
        }
    }

    class OptionCard : CardPanel
    {
        public string CardTitle;
        public string CardDesc;
        public bool Selected;
        public event EventHandler SelectedChanged;

        Label titleLabel;
        Label descLabel;
        int radioX = 18;
        bool hovered;

        public OptionCard(string title, string desc, int height)
        {
            CardTitle = title;
            CardDesc = desc;
            Height = height;
            Radius = 10;
            BorderColor = T.CardBorder;
            FillColor = Color.White;

            titleLabel = new Label();
            titleLabel.Text = title;
            titleLabel.Font = T.FH3;
            titleLabel.ForeColor = T.Text;
            titleLabel.AutoSize = false;
            titleLabel.BackColor = Color.Transparent;
            titleLabel.UseMnemonic = false;
            titleLabel.SetBounds(52, 12, 640, 22);

            descLabel = new Label();
            descLabel.Text = desc;
            descLabel.Font = T.FSmall;
            descLabel.ForeColor = T.Text2;
            descLabel.AutoSize = false;
            descLabel.BackColor = Color.Transparent;
            descLabel.UseMnemonic = false;
            descLabel.SetBounds(52, 38, 640, height - 44);

            Controls.Add(titleLabel);
            Controls.Add(descLabel);

            Click += delegate { Choose(); };
            titleLabel.Click += delegate { Choose(); };
            descLabel.Click += delegate { Choose(); };
            Cursor = Cursors.Hand;
            foreach (Control c in Controls) c.Cursor = Cursors.Hand;
            EventHandler enter = delegate { hovered = true; Sync(); };
            EventHandler leave = delegate { hovered = false; Sync(); };
            MouseEnter += enter; MouseLeave += leave;
            titleLabel.MouseEnter += enter; titleLabel.MouseLeave += leave;
            descLabel.MouseEnter += enter; descLabel.MouseLeave += leave;
        }

        public void Choose()
        {
            if (!Selected)
            {
                Selected = true;
                Sync();
                if (SelectedChanged != null) SelectedChanged(this, EventArgs.Empty);
            }
        }

        public void SetSelectedNoEvent(bool value)
        {
            Selected = value;
            Sync();
        }

        public void Sync()
        {
            BorderColor = Selected ? T.Accent : (hovered ? Color.FromArgb(170, 202, 200) : T.CardBorder);
            BorderWidth = Selected ? 2f : 1f;
            FillColor = Selected ? Color.FromArgb(243, 252, 250) : (hovered ? Color.FromArgb(249, 251, 253) : Color.White);
            Stripe = Selected ? T.Accent : Color.Empty;
            Invalidate();
        }

        protected override void OnResize(EventArgs e)
        {
            base.OnResize(e);
            if (!T.Scaled) return;
            int margin = T.Px(72);
            if (titleLabel != null) titleLabel.Width = Width - margin;
            if (descLabel != null) descLabel.Width = Width - margin;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            float s = T.DpiScale;
            Rectangle r = new Rectangle((int)Math.Round(radioX * s), (int)Math.Round(18 * s),
                (int)Math.Round(18 * s), (int)Math.Round(18 * s));
            using (Pen p = new Pen(Selected ? T.Accent : Color.FromArgb(203, 213, 225), Math.Max(1.5f, 2f * T.DpiScale)))
            {
                g.DrawEllipse(p, r);
            }
            if (Selected)
            {
                using (SolidBrush b = new SolidBrush(T.Accent))
                {
                    int inset = Math.Max(3, r.Width / 3);
                    g.FillEllipse(b, new Rectangle(r.X + inset, r.Y + inset,
                        Math.Max(2, r.Width - inset * 2), Math.Max(2, r.Height - inset * 2)));
                }
            }
        }
    }

    class HeaderBar : Control
    {
        public string Version;
        public string Subtitle = "相机固件刷入助手 · 一步一步完成安装";
        public LinkButton ToolsButton;
        public LinkButton HelpButton;
        public event EventHandler LogoFiveClicks;
        int logoClicks;
        DateTime logoLastClick = DateTime.MinValue;
        bool layoutLocked;

        public HeaderBar()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            BackColor = T.HeaderTop;

            ToolsButton = new LinkButton();
            ToolsButton.Text = "工具箱";
            ToolsButton.Font = T.FBodyBold;
            ToolsButton.ForeColor = Color.White;
            ToolsButton.LinkColor = Color.White;
            ToolsButton.HoverText = Color.White;
            ToolsButton.FillColor = Color.FromArgb(31, 124, 115);
            ToolsButton.HoverFill = Color.FromArgb(41, 154, 142);
            ToolsButton.Pill = true;
            ToolsButton.Underline = false;
            ToolsButton.Size = new Size(78, 34);

            HelpButton = new LinkButton();
            HelpButton.Text = "使用说明";
            HelpButton.Font = T.FBodyBold;
            HelpButton.ForeColor = Color.White;
            HelpButton.LinkColor = Color.White;
            HelpButton.HoverText = Color.White;
            HelpButton.FillColor = Color.FromArgb(31, 124, 115);
            HelpButton.HoverFill = Color.FromArgb(41, 154, 142);
            HelpButton.Pill = true;
            HelpButton.Underline = false;
            HelpButton.Size = new Size(92, 34);

            Controls.Add(ToolsButton);
            Controls.Add(HelpButton);
        }

        protected override void OnResize(EventArgs e)
        {
            base.OnResize(e);
            if (layoutLocked) return;
            PositionButtons();
        }

        /// <summary>左上角 NOVA GX9 logo 区域连续点 5 下（每次间隔 ≤1.5 秒）触发隐藏入口（预览模式）。</summary>
        protected override void OnMouseUp(MouseEventArgs e)
        {
            base.OnMouseUp(e);
            if (e.Button != MouseButtons.Left) return;
            float s = Height / 66f;
            if (e.X < 0 || e.X > P(286, s) || e.Y < 0 || e.Y > Height)
            {
                logoClicks = 0;
                return;
            }
            DateTime now = DateTime.Now;
            if (logoClicks > 0 && (now - logoLastClick).TotalMilliseconds <= 1500.0) logoClicks++;
            else logoClicks = 1;
            logoLastClick = now;
            if (logoClicks >= 5)
            {
                logoClicks = 0;
                EventHandler h = LogoFiveClicks;
                if (h != null) h(this, EventArgs.Empty);
            }
        }

        public void LockLayout(bool value)
        {
            layoutLocked = value;
        }

        public void PositionButtons()
        {
            if (HelpButton != null)
            {
                int h = T.Q(34);
                HelpButton.Size = new Size(T.Q(92), h);
                HelpButton.Location = new Point(Width - T.Q(108), T.Q(17));
                ToolsButton.Size = new Size(T.Q(78), h);
                ToolsButton.Location = new Point(Width - T.Q(200), T.Q(17));
            }
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            float s = Height / 66f;
            using (LinearGradientBrush b = new LinearGradientBrush(
                new Rectangle(0, 0, Width, Height), T.HeaderTop, T.HeaderBottom, 0f))
            {
                g.FillRectangle(b, ClientRectangle);
            }

            // logo mark: rounded square + camera glyph
            Rectangle mark = new Rectangle(P(26, s), P(16, s), P(34, s), P(34, s));
            using (GraphicsPath p = T.Round(mark, P(9, s)))
            using (SolidBrush b = new SolidBrush(Color.FromArgb(31, 142, 132)))
            {
                g.FillPath(b, p);
            }
            using (Pen pen = new Pen(Color.FromArgb(210, 250, 244), 1.6f * s))
            {
                Rectangle body = new Rectangle(P(33, s), P(25, s), P(20, s), P(15, s));
                g.DrawRectangle(pen, body);
                g.DrawEllipse(pen, P(38, s), P(28, s), P(10, s), P(10, s));
                g.DrawLine(pen, P(37, s), P(22, s), P(40, s), P(22, s));
            }

            using (Font titleFont = T.F(15f, FontStyle.Bold))
            {
                Rectangle tr = new Rectangle(P(72, s), P(12, s), P(400, s), P(26, s));
                TextRenderer.DrawText(g, "NOVA GX9", titleFont, tr, Color.White,
                    TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
                if (!string.IsNullOrEmpty(Version))
                {
                    Size tv = TextRenderer.MeasureText("NOVA GX9", titleFont, new Size(int.MaxValue, int.MaxValue),
                        TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
                    int vx = tr.X + tv.Width + P(14, s);
                    int maxW = (Width - P(232, s)) - vx;
                    if (maxW > P(70, s))
                    {
                        Size vs = TextRenderer.MeasureText(Version, T.FSmall, new Size(int.MaxValue, int.MaxValue),
                            TextFormatFlags.NoPrefix);
                        int pw = Math.Min(maxW, vs.Width + P(20, s));
                        Rectangle pr = new Rectangle(vx, P(17, s), pw, P(22, s));
                        using (GraphicsPath vp = T.Round(pr, P(11, s)))
                        using (SolidBrush vb = new SolidBrush(Color.FromArgb(44, 255, 255, 255)))
                        {
                            g.FillPath(vb, vp);
                        }
                        TextRenderer.DrawText(g, Version, T.FSmall,
                            new Rectangle(pr.X + P(10, s), pr.Y, pr.Width - P(20, s), pr.Height),
                            Color.FromArgb(212, 240, 238),
                            TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
                    }
                }
            }
            TextRenderer.DrawText(g, string.IsNullOrEmpty(Subtitle) ? "相机固件刷入助手 · 一步一步完成安装" : Subtitle, T.FSmall,
                new Rectangle(P(72, s), P(37, s), P(640, s), P(20, s)),
                Color.FromArgb(168, 203, 208), TextFormatFlags.NoPrefix | TextFormatFlags.NoPadding);
        }

        static int P(float v, float s)
        {
            return (int)Math.Round(v * s);
        }
    }

    class FooterBar : Control
    {
        public RButton Prev;
        public RButton Next;
        public string Hint = "";
        bool layoutLocked;

        public FooterBar()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            BackColor = Color.White;

            Prev = new RButton();
            Prev.Text = "上一步";
            Prev.Normal = Color.White;
            Prev.Hover = Color.FromArgb(241, 245, 249);
            Prev.Down = Color.FromArgb(226, 232, 240);
            Prev.Border = Color.FromArgb(203, 213, 225);
            Prev.ForeColor = Color.FromArgb(51, 65, 85);
            Prev.Size = new Size(120, 42);

            Next = new RButton();
            Next.Text = "下一步";
            Next.Size = new Size(170, 42);

            Controls.Add(Prev);
            Controls.Add(Next);
        }

        protected override void OnResize(EventArgs e)
        {
            base.OnResize(e);
            if (layoutLocked) return;
            PositionButtons();
        }

        public void LockLayout(bool value)
        {
            layoutLocked = value;
        }

        public void PositionButtons()
        {
            if (Next != null)
            {
                int y = T.Q(12);
                Prev.Size = new Size(T.Q(120), T.Q(42));
                Next.Size = new Size(T.Q(170), T.Q(42));
                Next.Location = new Point(Width - T.Q(30) - Next.Width, y);
                Prev.Location = new Point(Next.Left - T.Q(12) - Prev.Width, y);
            }
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.Clear(Color.White);
            using (Pen p = new Pen(Color.FromArgb(232, 237, 243), Math.Max(1f, T.DpiScale)))
            {
                g.DrawLine(p, 0, 0, Width, 0);
            }
            if (!string.IsNullOrEmpty(Hint))
            {
                float s = Height / 64f;
                TextRenderer.DrawText(g, Hint, T.FSmall,
                    new Rectangle((int)Math.Round(28 * s), 0, Width - (int)Math.Round(380 * s), Height), T.Muted,
                    TextFormatFlags.VerticalCenter | TextFormatFlags.NoPrefix | TextFormatFlags.EndEllipsis);
            }
        }
    }
}
